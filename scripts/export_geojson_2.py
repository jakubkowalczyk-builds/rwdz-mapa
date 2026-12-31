# export_geojson.py
import os
import json
import pandas as pd
from sqlalchemy import create_engine, text
from kategoryzator import categorize_investment

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)


def export_to_geojson():
    print("Pobieranie najnowszych danych dla mapy...")
    with engine.connect() as conn:
        query = text("""
            SELECT 
                nr_wniosku,             -- row[0]
                rodzaj_inwestycji,      -- row[1]
                szczegoly_inwestycji,   -- row[2]
                miejscowosc,            -- row[3]
                ulica,                  -- row[4]
                nr_domu,                -- row[5]
                status,                 -- row[6]
                data_wplywu,            -- row[7]
                ST_AsGeoJSON(geom) as geometry -- row[8]
            FROM raw_gunb 
            WHERE geom IS NOT NULL AND data_wplywu IS NOT NULL
            ORDER BY data_wplywu DESC
        """)
        records = conn.execute(query).fetchall()

        features = []
        for row in records:
            # Timestamp z row[7] (data_wplywu)
            try:
                timestamp = int(pd.Timestamp(row[7]).timestamp() * 1000)
            except:
                timestamp = 946684800000

            rodzaj = row[1] if row[1] else ""
            szczegoly = row[2] if row[2] else ""

            # Kategoryzacja za pomocą zewnętrznego modułu
            clean_category = categorize_investment(rodzaj, szczegoly)

            feature = {
                "type": "Feature",
                "geometry": json.loads(row[8]), # Geometria przesunęła się na row[8]
                "properties": {
                    "nr_wniosku": row[0],
                    "szczegoly_inwestycji": szczegoly if szczegoly else rodzaj,
                    "miejscowosc": row[3],
                    "ulica": row[4],
                    "nr_domu": row[5],
                    "status": row[6],
                    "data_wplywu": str(row[7]),
                    "timestamp": timestamp,
                    "category": clean_category
                }
            }
            features.append(feature)

        geojson = {"type": "FeatureCollection", "features": features}

        with open("rwdz-map/public/pozwolenia_probka.geojson", "w", encoding="utf-8") as f:
            json.dump(geojson, f, ensure_ascii=False)

        print("Gotowe! GeoJSON zaktualizowany.")

if __name__ == "__main__":
    export_to_geojson()