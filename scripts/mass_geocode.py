import os
import requests
from sqlalchemy import create_engine, text
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm  # Importujemy pasek postępu

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)


def format_teryt_for_api(raw_teryt):
    if not raw_teryt:
        return None
    parts = raw_teryt.split('.')
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1].zfill(4)}.{parts[3]}"
    elif len(parts) == 3:
        return f"{parts[0]}.{parts[1].zfill(4)}.{parts[2]}"
    return raw_teryt


# Funkcja dla pojedynczego "Wątku" (Workera)
def fetch_from_uldk(row):
    db_id = row[0]
    raw_teryt = row[1]
    clean_teryt = format_teryt_for_api(raw_teryt)

    url = f"https://uldk.gugik.gov.pl/?request=GetParcelById&id={clean_teryt}&result=geom_wkt&srid=4326"

    try:
        response = requests.get(url, timeout=10)
        lines = response.text.split('\n')

        if lines[0].strip() == '0' and len(lines) > 1:
            wkt_data = lines[1].strip()

            # TARCZA: Jeśli string jest ogromny (np. > 500 tys. znaków) lub nie zawiera słowa POLYGON,
            # to znaczy, że API GUGiK wypluło śmieci. Traktujemy to jako brak danych.
            if "POLYGON" not in wkt_data.upper() or len(wkt_data) > 500000:
                return {"status": "NOT_FOUND", "id": db_id, "wkt": None, "teryt": f"CORRUPTED_{clean_teryt}"}

            return {"status": "OK", "id": db_id, "wkt": wkt_data, "teryt": clean_teryt}
        else:
            return {"status": "NOT_FOUND", "id": db_id, "wkt": None, "teryt": f"NOT_FOUND_{clean_teryt}"}

    except requests.RequestException:
        return {"status": "ERROR", "id": db_id, "wkt": None, "teryt": clean_teryt}


def mass_geocode():
    batch_size = 5000
    max_workers = 10  # 10 jednoczesnych zapytań

    with engine.connect() as conn:
        # Liczymy ile nam dokładnie zostało do zrobienia (pomijamy te już oznaczone jako NOT_FOUND)
        count_query = text("""
            SELECT COUNT(*) FROM raw_gunb 
            WHERE geom IS NULL 
            AND id_dzialki_teryt NOT LIKE 'NOT_FOUND_%' 
            AND id_dzialki_teryt NOT LIKE 'CORRUPTED_%'
        """)
        total_left = conn.execute(count_query).scalar()

        if total_left == 0:
            print("Wszystko wygeokodowane! Baza jest pełna.")
            return

        print(f"Rozpoczynam masowe geokodowanie. Zostało do pobrania: {total_left} rekordów.")

        # Inicjujemy pasek postępu
        with tqdm(total=total_left, desc="Przetwarzanie") as pbar:
            while True:
                # Pobieramy jedną paczkę
                query = text(f"""
                    SELECT id, id_dzialki_teryt 
                    FROM raw_gunb 
                    WHERE geom IS NULL 
                    AND id_dzialki_teryt NOT LIKE 'NOT_FOUND_%' 
                    AND id_dzialki_teryt NOT LIKE 'CORRUPTED_%'
                    LIMIT {batch_size}
                """)
                records = conn.execute(query).fetchall()

                if not records:
                    break  # Koniec danych

                updates_wkt = []
                updates_not_found = []

                # Odpalamy pulę wątków
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    futures = [executor.submit(fetch_from_uldk, row) for row in records]

                    for future in as_completed(futures):
                        res = future.result()
                        if res["status"] == "OK":
                            updates_wkt.append({"wkt": res["wkt"], "id": res["id"]})
                        elif res["status"] == "NOT_FOUND":
                            updates_not_found.append({"failed_teryt": res["teryt"], "id": res["id"]})

                        # Aktualizujemy pasek za każdym przetworzonym rekordem
                        pbar.update(1)

                # Zapisujemy paczkę do bazy (Mass Update)
                if updates_wkt:
                    update_geom_query = text("""
                        UPDATE raw_gunb 
                        SET geom = ST_Centroid(ST_GeomFromText(:wkt, 4326)) 
                        WHERE id = :id
                    """)
                    conn.execute(update_geom_query, updates_wkt)

                if updates_not_found:
                    update_failed_query = text("""
                        UPDATE raw_gunb 
                        SET id_dzialki_teryt = :failed_teryt 
                        WHERE id = :id
                    """)
                    conn.execute(update_failed_query, updates_not_found)

                # Commitujemy całą paczkę 5000 naraz
                conn.commit()


if __name__ == "__main__":
    mass_geocode()