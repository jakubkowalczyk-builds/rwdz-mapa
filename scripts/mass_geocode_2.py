import os
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from sqlalchemy import create_engine, text
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

# Konfiguracja sesji z automatycznym ponawianiem przy błędach GUGiK
session = requests.Session()
retry = Retry(connect=3, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
adapter = HTTPAdapter(max_retries=retry)
session.mount('http://', adapter)
session.mount('https://', adapter)


def format_teryt_for_api(raw_teryt):
    if not raw_teryt:
        return None
    parts = raw_teryt.split('.')
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1].zfill(4)}.{parts[3]}"
    elif len(parts) == 3:
        return f"{parts[0]}.{parts[1].zfill(4)}.{parts[2]}"
    return raw_teryt


def fetch_from_uldk(raw_teryt):
    clean_teryt = format_teryt_for_api(raw_teryt)
    url = f"https://uldk.gugik.gov.pl/?request=GetParcelById&id={clean_teryt}&result=geom_wkt&srid=4326"

    try:
        response = session.get(url, timeout=10)
        lines = response.text.split('\n')

        if lines[0].strip() == '0' and len(lines) > 1:
            wkt_data = lines[1].strip()
            if "POLYGON" not in wkt_data.upper() or len(wkt_data) > 500000:
                return {"status": "NOT_FOUND", "wkt": None, "raw_teryt": raw_teryt, "clean_teryt": clean_teryt}

            return {"status": "OK", "wkt": wkt_data, "raw_teryt": raw_teryt, "clean_teryt": clean_teryt}
        else:
            return {"status": "NOT_FOUND", "wkt": None, "raw_teryt": raw_teryt, "clean_teryt": clean_teryt}

    except Exception:
        return {"status": "ERROR", "wkt": None, "raw_teryt": raw_teryt, "clean_teryt": clean_teryt}


def mass_geocode():
    batch_size = 3000
    max_workers = 3  # "Wolniej znaczy szybciej" w przypadku GUGiK-u

    with engine.connect() as conn:
        # Liczymy tylko UNIKALNE działki do pobrania
        count_query = text("""
            SELECT COUNT(DISTINCT id_dzialki_teryt) 
            FROM raw_gunb 
            WHERE geom IS NULL 
            AND id_dzialki_teryt NOT LIKE 'NOT_FOUND_%' 
            AND id_dzialki_teryt NOT LIKE 'CORRUPTED_%'
        """)
        total_unique_left = conn.execute(count_query).scalar()

        if total_unique_left == 0:
            print("Wszystko wygeokodowane!")
            return

        print(f"Rozpoczynam masowe geokodowanie. Unikalnych działek do odpytania: {total_unique_left}")

        with tqdm(total=total_unique_left, desc="Odpytywanie GUGiK") as pbar:
            while True:
                # Pobieramy paczkę UNIKALNYCH terytów
                query = text(f"""
                    SELECT DISTINCT id_dzialki_teryt 
                    FROM raw_gunb 
                    WHERE geom IS NULL 
                    AND id_dzialki_teryt NOT LIKE 'NOT_FOUND_%' 
                    AND id_dzialki_teryt NOT LIKE 'CORRUPTED_%'
                    LIMIT {batch_size}
                """)
                records = conn.execute(query).fetchall()

                if not records:
                    break

                # Lista samych TERYTów
                teryt_list = [row[0] for row in records]

                updates_wkt = []
                updates_not_found = []

                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    futures = [executor.submit(fetch_from_uldk, teryt) for teryt in teryt_list]

                    for future in as_completed(futures):
                        res = future.result()
                        if res["status"] == "OK":
                            updates_wkt.append({"wkt": res["wkt"], "raw_teryt": res["raw_teryt"]})
                        elif res["status"] == "NOT_FOUND":
                            updates_not_found.append(
                                {"failed_teryt": f"NOT_FOUND_{res['clean_teryt']}", "raw_teryt": res["raw_teryt"]})

                        pbar.update(1)

                # Aktualizujemy BAZĘ po oryginalnym TERYCIE (jeden strzał uzupełnia często wiele wniosków!)
                if updates_wkt:
                    update_geom_query = text("""
                        UPDATE raw_gunb 
                        SET geom = ST_Centroid(ST_GeomFromText(:wkt, 4326)) 
                        WHERE id_dzialki_teryt = :raw_teryt AND geom IS NULL
                    """)
                    conn.execute(update_geom_query, updates_wkt)

                if updates_not_found:
                    update_failed_query = text("""
                        UPDATE raw_gunb 
                        SET id_dzialki_teryt = :failed_teryt 
                        WHERE id_dzialki_teryt = :raw_teryt AND geom IS NULL
                    """)
                    conn.execute(update_failed_query, updates_not_found)

                conn.commit()


if __name__ == "__main__":
    mass_geocode()