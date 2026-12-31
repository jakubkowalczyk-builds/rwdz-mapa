# analyze_inne.py
import os
import re
from collections import Counter
from sqlalchemy import create_engine, text
from kategoryzator import categorize_investment

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

# "Stop words" - słowa, które ignorujemy, bo nic nie znaczą w kontekście funkcji budynku
STOP_WORDS = {
    "budowa", "przebudowa", "rozbudowa", "nadbudowa", "zmiana", "budynku", "budynków",
    "obiektu", "obiektów", "wraz", "na", "z", "w", "i", "do", "oraz", "dla", "o",
    "infrastrukturą", "części", "sposobu", "użytkowania", "nie", "niż", "bez", "pod",
    "budowlany", "budowlanych", "wykonanie", "inny", "inne", "niezbędną", "techniczną",
    "zagospodarowanie", "terenu", "robót", "roboty", "budowlane", "rozbiórka",
    "wewnętrznej", "zewnętrznej", "wewnętrzna", "wewn", "bud", "budowę",
    "decyzji", "zakresie", "pozwolenia", "dnia", "dec", "przebud", "zamienny",
    "dar", "remont", "projekt",
    # --- NOWE ŚMIECI (Cięcie ostateczne) ---
    "pozwoleniu", "projektu", "nad", "zmiany", "etap", "dwóch", "przebudową",
    "towarzyszącą", "przy", "budowlanego", "zagospodarowania", "budynek",
    "konstrukcji", "indywidualnej", "pomieszczeń", "elewacji", "dachu", "odcinku"
}


def run_analysis():
    print("Pobieranie wszystkich wniosków z bazy...")
    with engine.connect() as conn:
        query = text("SELECT rodzaj_inwestycji, szczegoly_inwestycji FROM raw_gunb")
        records = conn.execute(query).fetchall()

    unmatched_texts = []

    # Kategoryzujemy wszystko "na sucho" w pamięci RAM
    for row in records:
        rodzaj = row[0] if row[0] else ""
        szczegoly = row[1] if row[1] else ""

        # Używamy logiki z naszego nowego modułu!
        if categorize_investment(rodzaj, szczegoly) == "inne":
            unmatched_texts.append(f"{rodzaj} {szczegoly}")

    print(f"\nZnaleziono {len(unmatched_texts)} wniosków nierozpoznanych (wpadły do 'inne').")
    print("Rozbijanie na atomy i liczenie...\n")

    words = []
    for raw_text in unmatched_texts:  # <--- TUTAJ MUSI BYĆ 'raw_text'
        # Usuwamy znaki zapytania, kropki, przecinki i zostawiamy same słowa
        clean_text = re.sub(r'[^\w\s]', ' ', raw_text.lower())
        for word in clean_text.split():
            # Filtrujemy śmieci (krótkie słowa, stop-wordsy i liczby/daty)
            if len(word) > 2 and word not in STOP_WORDS and not word.isdigit():
                words.append(word)

    # Liczymy częstotliwość występowania każdego słowa
    counter = Counter(words)

    print("--- TOP 30 BRAKUJĄCYCH SŁÓW KLUCZOWYCH ---")
    for word, count in counter.most_common(30):
        print(f"[{count} razy] : {word}")

    print(
        "\nPRO-TIP: Znajdź ciekawe słowa na liście, dopisz je do słownika w 'kategoryzator.py' i odpal ten skrypt ponownie!")


if __name__ == "__main__":
    run_analysis()