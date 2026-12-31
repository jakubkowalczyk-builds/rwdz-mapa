import os
import pandas as pd
from sqlalchemy import create_engine, text

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

# ==============================================================================
# KONFIGURACJA KOLUMN (TUTAJ ZMIENIASZ KOLUMNĘ ŹRÓDŁOWĄ Z CSV)
# ==============================================================================
# Nazwa kolumny z pliku CSV, którą chcesz wziąć jako nowe źródło tekstowe
CSV_SOURCE_COLUMN = 'rodzaj_inwestycji'  # <--- TUTAJ WPISZ INNĄ NAZWĘ KOLUMNY Z CSV
# ==============================================================================

print("1. Wczytywanie pliku CSV (tylko potrzebne kolumny)...")
# Wczytujemy tylko kolumnę kluczową do weryfikacji oraz kolumnę z nową treścią
df = pd.read_csv(
    'wynik_lodzkie.csv.csv',
    sep=';',
    usecols=['numer_gunb', CSV_SOURCE_COLUMN],
    low_memory=False,
    encoding='utf-8'
)

print("2. Czyszczenie danych wejściowych...")
# Usuwamy białe znaki i odrzucamy wiersze, które nie mają numeru urzędu (klucza)
df['numer_gunb'] = df['numer_gunb'].astype(str).str.strip()
df = df.dropna(subset=['numer_gunb'])

# Mapujemy dane na prostą strukturę pod tabelę tymczasową
df_temp = pd.DataFrame({
    'nr_wniosku': df['numer_gunb'],
    'nowa_wartosc': df[CSV_SOURCE_COLUMN]
})

# Usuwamy duplikaty klucza w pliku CSV, żeby baza wiedziała dokładnie czym nadpisać
df_temp = df_temp.drop_duplicates(subset=['nr_wniosku'])

print("3. Łączenie z bazą danych i tworzenie tabeli tymczasowej...")
with engine.connect() as conn:
    # Tworzymy fizyczną tabelę pomocniczą w bazie
    conn.execute(text("DROP TABLE IF EXISTS temp_update_table;"))
    conn.execute(text("""
        CREATE TABLE temp_update_table (
            nr_wniosku TEXT,
            nowa_wartosc TEXT
        );
    """))
    conn.commit()

    print("4. Wgrywanie nowych wartości do tabeli pomocniczej...")
    df_temp.to_sql('temp_update_table', engine, if_exists='append', index=False)

    print("5. Uruchamianie bezpiecznego UPDATE z weryfikacją rekordu...")
    # Zapytanie upewnia się, że nr_wniosku w bazie odpowiada dokładnie temu z CSV (JOIN)
    # i modyfikuje TYLKO kolumnę rodzaj_inwestycji
    update_query = text("""
        UPDATE raw_gunb
        SET rodzaj_inwestycji = temp.nowa_wartosc
        FROM temp_update_table temp
        WHERE raw_gunb.nr_wniosku = temp.nr_wniosku;
    """)

    result = conn.execute(update_query)
    conn.commit()

    print(f"-> Pomyślnie zaktualizowano: {result.rowcount} rekordów w bazie.")

    # Sprzątanie
    conn.execute(text("DROP TABLE IF EXISTS temp_update_table;"))
    conn.commit()

print("\nOperacja zakończona sukcesem!")