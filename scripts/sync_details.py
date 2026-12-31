import os
import pandas as pd
from sqlalchemy import create_engine, text

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

print("1. Wczytywanie pliku CSV...")
df = pd.read_csv('wynik_lodzkie.csv', sep=';', low_memory=False, encoding='utf-8')

print("2. Mapowanie danych...")


def build_teryt(row):
    try:
        if pd.isna(row['jednosta_numer_ew']) or pd.isna(row['obreb_numer']) or pd.isna(row['numer_dzialki']):
            return None
        return f"{str(row['jednosta_numer_ew']).strip()}.{str(row['obreb_numer']).strip().zfill(4)}.{str(row['numer_dzialki']).strip()}"
    except:
        return None


df['teryt_do_laczenia'] = df.apply(build_teryt, axis=1)

df_temp = pd.DataFrame({
    'nr_wniosku': df['numer_urzad'],
    'teryt': df['teryt_do_laczenia'],
    'szczegoly': df['nazwa_zam_budowlanego']  # <--- Ciągniemy dokładny opis
})

df_temp['nr_wniosku'] = df_temp['nr_wniosku'].astype(str).str.strip()
df_temp = df_temp.dropna(subset=['nr_wniosku', 'teryt'])
df_temp = df_temp.drop_duplicates(subset=['nr_wniosku', 'teryt'])

print("3. Przesyłanie tabeli tymczasowej...")
with engine.connect() as conn:
    conn.execute(text("DROP TABLE IF EXISTS temp_szczegoly_table;"))
    conn.execute(text("CREATE TABLE temp_szczegoly_table (nr_wniosku TEXT, teryt TEXT, szczegoly TEXT);"))
    conn.commit()

    df_temp.to_sql('temp_szczegoly_table', engine, if_exists='append', index=False)

    print("4. Magia SQL - UPDATE szczegółów...")
    update_query = text("""
        UPDATE raw_gunb
        SET szczegoly_inwestycji = temp.szczegoly
        FROM temp_szczegoly_table temp
        WHERE raw_gunb.nr_wniosku = temp.nr_wniosku
        AND REPLACE(REPLACE(raw_gunb.id_dzialki_teryt, 'NOT_FOUND_', ''), 'CORRUPTED_', '') = temp.teryt;
    """)

    result = conn.execute(update_query)
    conn.commit()
    print(f"-> Sukces! Dodano szczegóły dla: {result.rowcount} rekordów.")
    conn.execute(text("DROP TABLE IF EXISTS temp_szczegoly_table;"))
    conn.commit()