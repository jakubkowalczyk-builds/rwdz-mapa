import os
import pandas as pd
from sqlalchemy import create_engine

# 1. Konfiguracja połączenia z Twoim lokalnym Dockerem
DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

print("Wczytywanie pliku CSV...")
# Zmień separator na taki, jaki masz w pliku (często w PL jest to średnik ';')
df = pd.read_csv('wynik_lodzkie.csv', sep=';', low_memory=False)
df = df.map(lambda x: x.strip() if isinstance(x, str) else x)

print("Czyszczenie i budowanie identyfikatorów TERYT...")


# Funkcja do klejenia pełnego numeru działki
def build_teryt(row):
    try:
        # Sprawdzamy, czy mamy wszystkie elementy
        if pd.isna(row['jednosta_numer_ew']) or pd.isna(row['obreb_numer']) or pd.isna(row['numer_dzialki']):
            return None

        jednostka = str(row['jednosta_numer_ew']).strip()
        # Obręb musi mieć 4 cyfry - zfill(4) dodaje zera wiodące
        obreb = str(row['obreb_numer']).strip().zfill(4)
        dzialka = str(row['numer_dzialki']).strip()

        return f"{jednostka}.{obreb}.{dzialka}"
    except:
        return None


# Aplikujemy funkcję do każdego wiersza, by stworzyć nową kolumnę
df['pelnoprawny_teryt'] = df.apply(build_teryt, axis=1)

df_clean = pd.DataFrame({
    'nr_wniosku': df['numer_urzad'],
    'data_wplywu': pd.to_datetime(df['data_wplywu_wniosku'], errors='coerce'),
    'miejscowosc': df['miasto'],
    'ulica': df['ulica'],
    'nr_domu': df['nr_domu'],
    'status': df['numer_decyzji_urzedu'].apply(lambda x: 'Wydano decyzję' if pd.notna(x) else 'W toku'),
    'rodzaj_inwestycji': df['nazwa_zam_budowlanego'],
    'id_dzialki_teryt': df['pelnoprawny_teryt']  # Gotowy kod dla API GUGiK
})

print("Usuwanie pustych wierszy i braków TERYT...")
df_clean = df_clean.dropna(subset=['nr_wniosku', 'id_dzialki_teryt'])

print("Zapisywanie do PostgreSQL...")
# Aktualizujemy tabelę raw_gunb o nową kolumnę id_dzialki_teryt (zastępujemy stare kolumny ewidencyjne)
df_clean.to_sql('raw_gunb', engine, if_exists='append', index=False)

print(f"Sukces! Załadowano {len(df_clean)} wyczyszczonych rekordów z gotowym TERYTem do bazy.")