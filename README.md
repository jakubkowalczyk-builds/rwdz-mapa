# RWDZ Mapa — Polish building permits map

An interactive map of building permit applications from the Polish **GUNB RWDZ**
*(Rejestr Wniosków o Pozwolenie na Budowę)* register, focused on the
**Łódzkie** voivodeship.

**203,525 geocoded records**, applications filed 2014–2026. Each point is a
permit application located to its cadastral parcel, coloured by investment
category and filtered by year.

> The repository ships a 20,000-feature deterministic sample
> (`rwdz-map/public/pozwolenia_probka.geojson`) so the app runs without
> the full dataset. See [Sample data](#sample-data).

## What it is

- **Mapbox GL map** of permit applications (heatmap at low zoom, points at
  high zoom).
- **Category filters**: residential, commercial/garages, utility networks,
  service/industrial, renewables (OZE), other.
- **Time filter**: year range slider.
- **Popups**: application number, locality/street, investment description,
  filing date.

Categories are inferred from the free-text investment description with a
keyword/regex classifier (`scripts/kategoryzator.py`), not from an official
classification.

## Pipeline

```
RWDZ CSV (wynik_lodzkie.csv)
        │  scripts/load_data.py        parse, build TERYT parcel ids
        ▼
PostgreSQL + PostGIS (table raw_gunb)
        │  scripts/geocode.py / mass_geocode*.py
        │  scripts/rescue_geocode*.py  fallbacks: parent parcel, precinct centre, address
        ▼                                     (GUGiK ULDK API + Nominatim)
raw_gunb.geom  (point: parcel centroid)
        │  scripts/kategoryzator.py    regex categorization
        │  scripts/export_geojson_2.py
        ▼
rwdz-map/public/pozwolenia_probka.geojson
        │  Next.js + Mapbox GL
        ▼
browser
```

Supporting scripts: `sync_csv.py`, `sync_details.py`, `update_column.py`
re-sync CSV columns into the database; `analyze_inne.py` prints the most
common unmatched words to help extend the categorizer; `export_geojson.py`
is a minimal first-export variant.

## Running locally

Requirements: Node.js 20+, Docker (for the PostGIS database).

```bash
cp .env.example .env        # set NEXT_PUBLIC_MAPBOX_TOKEN, POSTGRES_PASSWORD
docker compose up -d db     # PostGIS 15-3.3 on localhost:5433 (adminer on :8078)

cd rwdz-map
npm ci
npm run dev                 # http://localhost:3000
```

The frontend reads `NEXT_PUBLIC_MAPBOX_TOKEN` from the environment (or from
`rwdz-map/.env.local` when running `npm` directly). Get a token at
<https://account.mapbox.com/access-tokens/>. Without a token the map does not
initialise.

To run the whole stack in Docker (`docker compose up --build`), the root
`.env` supplies both the database password and the Mapbox build arg.

For the Python pipeline install `pandas`, `sqlalchemy`, `psycopg2-binary`,
`requests`, `tqdm`, and export `DATABASE_URL`; every script fails fast if
`DATABASE_URL` is missing.

## Repository layout

```
rwdz-map/          Next.js 16 app (Mapbox GL)
  app/                  page.tsx (map + filters), layout.tsx, globals.css
  public/               sample GeoJSON + static assets
  Dockerfile
docker-compose.yml      PostGIS, adminer, frontend
scripts/                Python data pipeline (RWDZ CSV -> GeoJSON)
tools/make_sample.py    regenerate the bundled sample from the full export
.env.example
```

## Sample data

The bundled `pozwolenia_probka.geojson` contains **every 10th** feature of the
full 203,525-feature export (20,000 features). Regenerate it with:

```bash
python3 tools/make_sample.py full.geojson rwdz-map/public/pozwolenia_probka.geojson
```

The full export is not published in this repository.

## Data source & licence

- Source data: **GUNB — Rejestr Wniosków o Pozwolenie na Budowę (RWDZ)**,
  <https://gumb.gov.pl> / <https://e-budownictwo.gunb.gov.pl>.
- Cadastral parcels: **GUGiK ULDK API** (<https://uldk.gugik.gov.pl>),
  address fallback via OpenStreetMap **Nominatim**.
- Data licence: **TBD** — to be confirmed before redistribution; see GUNB
  and GUGiK terms for the respective source layers.
- Code licence: **TBD**.

## Limitations

- **Approximate locations.** Points are parcel centroids, or coarser
  fallbacks (parent parcel, precinct centre, street address, locality centre)
  when a parcel could not be resolved. They are not building footprints.
- **Indicative only.** Not an official register; always verify against the
  competent architectural-administrative authority.
- **Category** is a heuristic regex classification of Polish free-text
  descriptions — some records land in `inne` (other) or are misclassified.
- **Coverage**: Łódzkie only; counts reflect geocoded applications, not all
  filings.
- **Screenshots**: screenshots to be added.

## TODO

- Add screenshots.
- Decide licence and add `LICENSE`.
