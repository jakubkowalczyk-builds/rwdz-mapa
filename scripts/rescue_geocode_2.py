import os
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from sqlalchemy import create_engine, text
from tqdm import tqdm

# Konfiguracja bazy danych
DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

# Konfiguracja sesji z automatycznym ponawianiem (ochrona przed chwilowymi padami GUGiK)
session = requests.Session()
retry = Retry(connect=3, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
adapter = HTTPAdapter(max_retries=retry)
session.mount('http://', adapter)
session.mount('https://', adapter)


def query_uldk(request_type, teryt):
    """
    Uniwersalna funkcja do odpytywania API ULDK.
    request_type: 'GetParcelById' lub 'GetPrecinctById'
    """
    url = f"https://uldk.gugik.gov.pl/?request={request_type}&id={teryt}&result=geom_wkt&srid=4326"
    try:
        resp = session.get(url, timeout=10)
        lines = resp.text.split('\n')
        # GUGiK zwraca '0' w pierwszej linii, jeśli znalazł wynik
        if lines[0].strip() == '0' and len(lines) > 1 and "POLYGON" in lines[1].upper():
            return lines[1].strip()
    except Exception:
        pass
    return None


def rescue_mission():
    print("🔍 Pobieranie uszkodzonych rekordów z bazy (tylko łódzkie)...")

    # --- KROK 1: Odczyt danych i natychmiastowe zamknięcie połączenia ---
    with engine.connect() as conn:
        # LIKE '...10%' gwarantuje, że bierzemy tylko województwo łódzkie (kod 10)
        query = text("""
            SELECT id, id_dzialki_teryt
            FROM raw_gunb
            WHERE geom IS NULL 
            AND (id_dzialki_teryt LIKE 'NOT_FOUND_10%' OR id_dzialki_teryt LIKE 'CORRUPTED_10%')
        """)
        records = conn.execute(query).fetchall()

        # Przenosimy dane do płaskiej struktury w pamięci Pythona
        data_to_process = [(row[0], row[1]) for row in records]

    total_records = len(data_to_process)
    if total_records == 0:
        print("✅ Brak rekordów do ratowania z woj. łódzkiego!")
        return

    print(f"🚑 Rozpoczynam misję ratunkową dla {total_records} wniosków...")

    stats = {
        "A_dzialka_matka": 0,
        "B_srodek_obrebu": 0,
        "porazka": 0
    }

    # --- KROK 2: Długotrwała pętla po lokalnej liście (bez blokowania bazy) ---
    for db_id, raw_teryt_flagged in tqdm(data_to_process, desc="Odpytywanie GUGiK"):
        # Oczyszczamy TERYT z roboczych prefixów
        clean_teryt = raw_teryt_flagged.replace('NOT_FOUND_', '').replace('CORRUPTED_', '')

        wkt_result = None
        dokladnosc = None

        # PLAN A: Działka Macierzysta (jeśli występuje podział)
        if '/' in clean_teryt:
            parent_teryt = clean_teryt.split('/')[0]
            wkt_result = query_uldk('GetParcelById', parent_teryt)

            if wkt_result:
                dokladnosc = 'DZIALKA_MACIERZYSTA'
                stats["A_dzialka_matka"] += 1

        # PLAN B: Środek Obrębu Ewidencyjnego (jeśli A zawiodło lub nie było ukośnika)
        if not wkt_result:
            parts = clean_teryt.split('.')
            # Oczekiwany format obrębu to przeważnie WWPPGG_R.XXXX
            if len(parts) >= 2:
                precinct_teryt = f"{parts[0]}.{parts[1]}"
                wkt_result = query_uldk('GetPrecinctById', precinct_teryt)

                if wkt_result:
                    dokladnosc = 'SRODEK_OBREBU'
                    stats["B_srodek_obrebu"] += 1

        # --- KROK 3: Punktowy zapis pomyślnych trafień ---
        if wkt_result and dokladnosc:
            update_query = text("""
                UPDATE raw_gunb 
                SET geom = ST_Centroid(ST_GeomFromText(:wkt, 4326)),
                    dokladnosc_lokalizacji = :dokladnosc
                WHERE id = :id
            """)

            # engine.begin() otwiera mikro-transakcję.
            # Automatycznie robi COMMIT i zamyka połączenie w ułamek sekundy po wyjściu z bloku with.
            with engine.begin() as save_conn:
                save_conn.execute(update_query, {
                    "wkt": wkt_result,
                    "dokladnosc": dokladnosc,
                    "id": db_id
                })
        else:
            stats["porazka"] += 1

    # --- KROK 4: Raport ---
    print("\n📊 --- RAPORT Z MISJI RATUNKOWEJ (ŁÓDZKIE) ---")
    print(f"Odzyskano przez działkę macierzystą: {stats['A_dzialka_matka']}")
    print(f"Odzyskano przez środek obrębu: {stats['B_srodek_obrebu']}")
    print(f"Brak możliwości lokalizacji w GUGiK: {stats['porazka']}")
    print(f"Skuteczność ratunku: {((total_records - stats['porazka']) / total_records * 100):.2f}%")


if __name__ == "__main__":
    rescue_mission()