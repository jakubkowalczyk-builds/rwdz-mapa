import os
import json
from sqlalchemy import create_engine, text

DB_URL = os.environ.get("DATABASE_URL")
if not DB_URL:
    raise SystemExit("DATABASE_URL is not set - copy .env.example to .env and export DATABASE_URL")
engine = create_engine(DB_URL)


def export_to_geojson():
    print("Pobieranie próbki danych z bazy...")
    with engine.connect() as conn:
        # Pobieramy 5000 najnowszych wygeokodowanych wniosków
        query = text("""
            SELECT 
                nr_wniosku, 
                rodzaj_inwestycji, 
                status,
                ST_AsGeoJSON(geom) as geometry
            FROM raw_gunb 
            WHERE geom IS NOT NULL 
            ORDER BY id DESC
            LIMIT 5000
        """)
        records = conn.execute(query).fetchall()

        features = []
        for row in records:
            feature = {
                "type": "Feature",
                "geometry": json.loads(row[3]),
                "properties": {
                    "nr_wniosku": row[0],
                    "inwestycja": row[1],
                    "status": row[2]
                }
            }
            features.append(feature)

        geojson = {
            "type": "FeatureCollection",
            "features": features
        }

        with open("rwdz-map/public/pozwolenia_probka.geojson", "w", encoding="utf-8") as f:
            json.dump(geojson, f, ensure_ascii=False)

        print("Zapisano do pozwolenia_probka.geojson!")


if __name__ == "__main__":
    export_to_geojson()