import os
import requests
import time
from sqlalchemy import create_engine, text
from tqdm import tqdm

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)

session = requests.Session()
session.headers.update({
    "User-Agent": "RWDZ-map/1.0"
})

def query_uldk(teryt):
    url = f"https://uldk.gugik.gov.pl/?request=GetParcelById&id={teryt}&result=geom_wkt&srid=4326"
    try:
        resp = session.get(url, timeout=10)
        lines = resp.text.split('\n')
        if lines[0].strip() == '0' and "POLYGON" in lines[1].upper():
            return lines[1].strip()
    except:
        pass
    return None

def query_nominatim(query_string):
    url = f"https://nominatim.openstreetmap.org/search?q={query_string}&format=json&limit=1&countrycodes=pl"
    try:
        time.sleep(1.1)
        resp = session.get(url, timeout=10)
        data = resp.json()
        if data and len(data) > 0:
            lon = data[0]['lon']
            lat = data[0]['lat']
            return f"POINT({lon} {lat})"
    except:
        pass
    return None

def rescue_mission():
    # 1. Pobieramy dane i OD RAZU zamykamy główne połączenie
    with engine.connect() as conn:
        query = text("""
            SELECT id, id_dzialki_teryt, miejscowosc, ulica, nr_domu
            FROM raw_gunb
            WHERE geom IS NULL 
            AND (id_dzialki_teryt LIKE 'NOT_FOUND_%' OR id_dzialki_teryt LIKE 'CORRUPTED_%')
        """)
        records = conn.execute(query).fetchall()
        
    total_records = len(records)
    if total_records == 0:
        print("Brak rekordów do ratowania!")
        return

    print(f"🚑 Wznawiam misję ratunkową. Zostało {total_records} wniosków...")
    
    stats = {"A_dzialka_matka": 0, "B_adres": 0, "C_wies": 0, "porazka": 0}

    # Pętla mieli dane na zewnątrz bazy
    for row in tqdm(records, desc="Ratowanie danych"):
        db_id = row[0]
        raw_teryt = row[1].replace('NOT_FOUND_', '').replace('CORRUPTED_', '')
        miejscowosc = row[2] or ""
        ulica = row[3] or ""
        nr_domu = row[4] or ""

        wkt_result = None
        dokladnosc = None

        if '/' in raw_teryt:
            parent_teryt = raw_teryt.split('/')[0]
            wkt_result = query_uldk(parent_teryt)
            if wkt_result:
                dokladnosc = 'DZIALKA_MACIERZYSTA'
                stats["A_dzialka_matka"] += 1

        if not wkt_result and miejscowosc and (ulica or nr_domu):
            adres_query = f"{ulica} {nr_domu}, {miejscowosc}"
            wkt_result = query_nominatim(adres_query)
            if wkt_result:
                dokladnosc = 'ADRES_BUDYNKU'
                stats["B_adres"] += 1

        if not wkt_result and miejscowosc:
            wkt_result = query_nominatim(miejscowosc)
            if wkt_result:
                dokladnosc = 'SRODEK_MIEJSCOWOSCI'
                stats["C_wies"] += 1

        # 2. Otwieramy bazę dosłownie na ułamek sekundy tylko dla pojedynczego zapisu
        if wkt_result and dokladnosc:
            update_query = text("""
                UPDATE raw_gunb 
                SET geom = ST_Centroid(ST_GeomFromText(:wkt, 4326)),
                    dokladnosc_lokalizacji = :dokladnosc
                WHERE id = :id
            """)
            try:
                # engine.begin() sam otwiera, zapisuje (commituje) i od razu zamyka
                with engine.begin() as save_conn:
                    save_conn.execute(update_query, {"wkt": wkt_result, "dokladnosc": dokladnosc, "id": db_id})
            except Exception as e:
                pass
        else:
            stats["porazka"] += 1

    print("\n📊 --- RAPORT Z MISJI RATUNKOWEJ ---")
    print(f"Odzyskano przez działkę macierzystą: {stats['A_dzialka_matka']}")
    print(f"Odzyskano przez adres: {stats['B_adres']}")
    print(f"Odzyskano przez środek miejscowości: {stats['C_wies']}")
    print(f"Nadal zaginione w akcji: {stats['porazka']}")
    print(f"Skuteczność ratunku: {((total_records - stats['porazka']) / total_records * 100):.2f}%")

if __name__ == "__main__":
    rescue_mission()
