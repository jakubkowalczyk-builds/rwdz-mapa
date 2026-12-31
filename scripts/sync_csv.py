import os
import pandas as pd
from sqlalchemy import create_engine, text

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

print("1. Wczytywanie pliku CSV...")
# Wczytujemy plik. Zakładam, że kolumny nazywają się 'numer_urzad', 'rodzaj_inwestycji' i 'numer_gunb'
df = pd.read_csv('wynik_lodzkie.csv', sep=';', low_memory=False, encoding='utf-8')

print("2. Odtwarzanie TERYT jako tarczy bezpieczeństwa...")


# Używamy tej samej logiki co przy imporcie, żeby wygenerować identyczny kod działki do parowania
def build_teryt(row):
    try:
        if pd.isna(row['jednosta_numer_ew']) or pd.isna(row['obreb_numer']) or pd.isna(row['numer_dzialki']):
            return None
        jednostka = str(row['jednosta_numer_ew']).strip()
        obreb = str(row['obreb_numer']).strip().zfill(4)
        dzialka = str(row['numer_dzialki']).strip()
        return f"{jednostka}.{obreb}.{dzialka}"
    except:
        return None


df['teryt_do_laczenia'] = df.apply(build_teryt, axis=1)

print("3. Przygotowanie paczki danych do aktualizacji...")
# Wyciągamy tylko to, co nas interesuje
df_temp = pd.DataFrame({
    'nr_wniosku': df['numer_urzad'],  # Klucz do parowania 1
    'teryt': df['teryt_do_laczenia'],  # Klucz do parowania 2
    'rodzaj_inwestycji': df['rodzaj_inwestycji'],  # Wartość do nadpisania
    'numer_gunb': df['numer_gunb']  # Nowa wartość
})

# Czyszczenie i usuwanie duplikatów (zostawiamy tylko unikalne pary wniosek + działka)
df_temp['nr_wniosku'] = df_temp['nr_wniosku'].astype(str).str.strip()
df_temp = df_temp.dropna(subset=['nr_wniosku', 'teryt'])
df_temp = df_temp.drop_duplicates(subset=['nr_wniosku', 'teryt'])

print("4. Łączenie z bazą i przesyłanie tabeli tymczasowej...")
with engine.connect() as conn:
    conn.execute(text("DROP TABLE IF EXISTS temp_sync_table;"))
    conn.execute(text("""
        CREATE TABLE temp_sync_table (
            nr_wniosku TEXT,
            teryt TEXT,
            rodzaj_inwestycji TEXT,
            numer_gunb TEXT
        );
    """))
    conn.commit()

    df_temp.to_sql('temp_sync_table', engine, if_exists='append', index=False)

    print("5. Bezpieczny UPDATE danych w bazie (Magia SQL)...")
    # To zapytanie aktualizuje DWIE kolumny naraz.
    # Wymaga idealnego dopasowania nr_wniosku oraz TERYT, omijając prefixy z geokodowania (NOT_FOUND).
    update_query = text("""
        UPDATE raw_gunb
        SET 
            rodzaj_inwestycji = temp.rodzaj_inwestycji,
            numer_gunb = temp.numer_gunb
        FROM temp_sync_table temp
        WHERE raw_gunb.nr_wniosku = temp.nr_wniosku
        AND REPLACE(REPLACE(raw_gunb.id_dzialki_teryt, 'NOT_FOUND_', ''), 'CORRUPTED_', '') = temp.teryt;
    """)

    result = conn.execute(update_query)
    conn.commit()
    print(f"-> Sukces! Zaktualizowano dokładnie {result.rowcount} rekordów.")

    # Sprzątanie
    conn.execute(text("DROP TABLE IF EXISTS temp_sync_table;"))
    conn.commit()

print("\nOperacja zakończona! Twoje geokodowanie zostało nietknięte.")