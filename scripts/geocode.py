import os
import requests
import time
from sqlalchemy import create_engine, text

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)


def format_teryt_for_api(raw_teryt):
    """Czyści i formatuje TERYT do standardu ULDK"""
    if not raw_teryt:
        return None

    parts = raw_teryt.split('.')
    if len(parts) == 4:
        jednostka = parts[0]
        obreb = parts[1].zfill(4)
        dzialka = parts[3]
        return f"{jednostka}.{obreb}.{dzialka}"
    elif len(parts) == 3:
        jednostka = parts[0]
        obreb = parts[1].zfill(4)
        dzialka = parts[2]
        return f"{jednostka}.{obreb}.{dzialka}"

    return raw_teryt


def geocode_database():
    with engine.connect() as conn:
        # Pobieramy paczkę 100 rekordów
        query = text(
            "SELECT id, id_dzialki_teryt FROM raw_gunb WHERE geom IS NULL AND id_dzialki_teryt IS NOT NULL LIMIT 100")
        records = conn.execute(query).fetchall()

        if not records:
            print("Wszystko wygeokodowane! Brak pustych rekordów.")
            return

        print(f"Pobrano {len(records)} rekordów do geokodowania...")
        success_count = 0

        for row in records:
            db_id = row[0]
            raw_teryt = row[1]
            clean_teryt = format_teryt_for_api(raw_teryt)

            # KLUCZOWA ZMIANA: Dodano &srid=4326 do URL
            url = f"https://uldk.gugik.gov.pl/?request=GetParcelById&id={clean_teryt}&result=geom_wkt&srid=4326"

            try:
                response = requests.get(url, timeout=5)
                lines = response.text.split('\n')

                # API ULDK zwraca '0' w pierwszej linii, gdy znajdzie działkę
                if lines[0].strip() == '0' and len(lines) > 1:
                    wkt_geom = lines[1].strip()

                    update_query = text("""
                        UPDATE raw_gunb 
                        SET geom = ST_Centroid(ST_GeomFromText(:wkt, 4326)) 
                        WHERE id = :id
                    """)
                    conn.execute(update_query, {"wkt": wkt_geom, "id": db_id})
                    conn.commit()
                    success_count += 1
                    print(f"[{success_count}] Zaktualizowano ID {db_id}: {clean_teryt}")
                else:
                    # Oznaczamy błędne rekordy jako "NOT_FOUND", żeby skrypt nie próbował ich w kółko geokodować
                    error_code = lines[0].strip() if len(lines) > 0 else "Brak odpowiedzi"
                    print(f"Brak działki w ULDK dla ID {db_id}: {clean_teryt} (Kod API: {error_code})")

                    mark_failed_query = text("""
                        UPDATE raw_gunb 
                        SET id_dzialki_teryt = :failed_teryt 
                        WHERE id = :id
                    """)
                    conn.execute(mark_failed_query, {"failed_teryt": f"NOT_FOUND_{clean_teryt}", "id": db_id})
                    conn.commit()

            except Exception as e:
                print(f"Błąd sieci dla ID {db_id}: {e}")

            time.sleep(0.1)

        print(f"\nZakończono paczkę! Wygeokodowano: {success_count}/{len(records)}")


if __name__ == "__main__":
    geocode_database()