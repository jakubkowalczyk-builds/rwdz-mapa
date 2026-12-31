# RWDZ Mapa — Polish building permits on a map

**English** | [Polski](README.pl.md)

[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Mapbox GL JS](https://img.shields.io/badge/Mapbox_GL_JS-3-4264FB?logo=mapbox&logoColor=white)](https://docs.mapbox.com/mapbox-gl-js/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![PostGIS](https://img.shields.io/badge/PostGIS-3.3-336791?logo=postgis&logoColor=white)](https://postgis.net/)
[![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

An interactive map of **203,525 building permit applications** filed in Poland's
**Łódzkie** voivodeship between **2014 and 2026**, built from the public **GUNB
RWDZ** register (*Rejestr Wniosków o Pozwolenie na Budowę*).

Every dot is a permit application placed on its cadastral parcel, coloured by
investment category (residential, utility networks, services, renewables, …),
filterable by year. I built the whole thing **solo**: the data ingestion and
geocoding pipeline, the text categoriser, and the frontend you see below.

![RWDZ Mapa — heatmap of building permit applications across the Łódzkie voivodeship](docs/screenshot-map.png)

![Zoomed into Łódź — a permit point with its details popup](docs/screenshot-detail.png)

<sub>Zoomed in: the heatmap turns into individual permit points; clicking one shows the application number, address, investment description and filing date.</sub>

> The repository ships a 20,000-feature deterministic sample
> (`rwdz-map/public/pozwolenia_probka.geojson`) so the app runs without
> the full dataset — see [Sample data](#sample-data).

## What I built

A solo end-to-end project, from a raw government CSV export to a production-style
Next.js app:

- **Data acquisition & parsing** — cleaned a 203k-row semicolon-separated GUNB
  RWDZ export, normalised addresses, dates and descriptions, and rebuilt full
  cadastral parcel identifiers (TERYT) from the precinct/parcel columns.
- **Geocoding with fallbacks** — resolved parcels to coordinates through the
  GUGiK ULDK API, with cascading fallbacks (parent parcel → precinct centre →
  address → locality centre via OpenStreetMap Nominatim) so no record is
  thrown away. Final result: 203,525 geocoded points.
- **Categorisation** — wrote a keyword/regex classifier that turns free-text
  investment descriptions into six investment categories.
- **Export** — flattened the enriched PostGIS table into a single GeoJSON that
  the browser can ship and filter client-side.
- **Frontend** — a full-screen Mapbox GL map with a density heatmap at low
  zoom, individual points at high zoom, category toggles, a year-range slider
  and click popups showing the application number, location, description and
  filing date.

## Architecture

```
GUNB RWDZ export (wynik_lodzkie.csv, 203,525 rows)
        │  scripts/load_data.py           parse, normalise, build TERYT parcel ids
        ▼
PostgreSQL 15 + PostGIS 3.3                table: raw_gunb
        │  scripts/geocode.py             GUGiK ULDK API → parcel centroid (geom)
        │  scripts/mass_geocode*.py       batch geocoding
        │  scripts/rescue_geocode*.py     fallbacks: parent parcel, precinct centre,
        │                                 street address (Nominatim), locality centre
        ▼
raw_gunb.geom (point)                      one point per application
        │  scripts/kategoryzator.py       regex/keyword categorisation
        │  scripts/export_geojson_2.py    categories + timestamps → single GeoJSON
        ▼
rwdz-map/public/pozwolenia_probka.geojson (sample)  /  full export (not public)
        │  Next.js 16 + Mapbox GL JS 3    heatmap + points + filters + popups
        ▼
browser (localhost:3000)
```

Supporting scripts: `sync_csv.py`, `sync_details.py`, `update_column.py`
re-sync CSV columns into the database; `analyze_inne.py` prints the most
common unmatched words to help extend the categoriser; `export_geojson.py`
is a minimal first-export variant; `tools/make_sample.py` regenerates the
bundled sample from the full export.

The Python pipeline reads `DATABASE_URL` from the environment and fails fast
if it is missing.

## Dataset

| | |
|---|---|
| Records | **203,525** geocoded permit applications |
| Years | **2014–2026** (filing date) |
| Region | **Łódzkie** voivodeship, Poland |
| Source | GUNB — Rejestr Wniosków o Pozwolenie na Budowę (RWDZ) |
| Geometry | Point — parcel centroid (see [Limitations](#limitations)) |

**Investment categories** (heuristic regex classifier over the free-text
description):

| Category | Records | Share |
|---|---:|---:|
| Residential (`mieszkalne`) | 92,323 | 45.4% |
| Utility networks / infrastructure (`infrastruktura`) | 71,008 | 34.9% |
| Commercial & garages (`gospodarcze`) | 20,312 | 10.0% |
| Other (`inne`) | 10,811 | 5.3% |
| Services / industry (`usługowe`) | 8,165 | 4.0% |
| Renewables — OZE (`oze`) | 906 | 0.4% |
| **Total** | **203,525** | **100%** |

Categories are inferred from the description, not from an official
classification — treat them as an analytical layer, not a legal one.

### Sample data

The bundled `pozwolenia_probka.geojson` contains **every 10th** feature of the
full 203,525-feature export (20,000 features). Regenerate it with:

```bash
python3 tools/make_sample.py full.geojson rwdz-map/public/pozwolenia_probka.geojson
```

The full export is not published in this repository.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 16 (App Router, Turbopack), React 19, TypeScript 5, Tailwind CSS 4 |
| Map | Mapbox GL JS 3, Mapbox Light basemap, GeoJSON source, heatmap + circle layers, `setFilter` expressions |
| Data pipeline | Python 3, pandas, SQLAlchemy, psycopg2, requests, tqdm |
| Storage | PostgreSQL 15 + PostGIS 3.3 (Docker image `postgis/postgis:15-3.3`) |
| Geocoding | GUGiK ULDK API (parcels), OpenStreetMap Nominatim (address fallback) |
| Infra | Docker Compose (PostGIS, Adminer, frontend), Next.js standalone Dockerfile |

## Quick start

Requirements: Node.js 20+, Docker.

```bash
cp .env.example .env        # set NEXT_PUBLIC_MAPBOX_TOKEN, POSTGRES_PASSWORD
docker compose up -d db     # PostGIS 15-3.3 on localhost:5433 (Adminer on :8078)

cd rwdz-map
npm ci
npm run dev                 # http://localhost:3000
```

The frontend reads `NEXT_PUBLIC_MAPBOX_TOKEN` from the environment (or from
`rwdz-map/.env.local` when running `npm` directly). Get a free token at
<https://account.mapbox.com/access-tokens/>. Without a token the map does not
initialise.

To run the whole stack in Docker (`docker compose up --build`), the root
`.env` supplies both the database password and the Mapbox build arg; the
frontend is then served on <http://localhost:3002>.

For the Python pipeline, install `pandas`, `sqlalchemy`, `psycopg2-binary`,
`requests`, `tqdm`, and export `DATABASE_URL` (see `.env.example`).

## Repository layout

```
rwdz-map/          Next.js 16 app (Mapbox GL)
  app/                  page.tsx (map + filters), layout.tsx, globals.css
  public/               sample GeoJSON + static assets
  Dockerfile
docker-compose.yml      PostGIS, Adminer, frontend
scripts/                Python data pipeline (RWDZ CSV → GeoJSON)
tools/make_sample.py    regenerate the bundled sample from the full export
docs/                   README screenshots
.env.example
```

## Limitations

- **Approximate locations.** Points are parcel centroids, or coarser fallbacks
  (parent parcel, precinct centre, street address, locality centre) when a
  parcel could not be resolved. They are not building footprints.
- **Indicative only.** This is not an official register. Always verify against
  the competent architectural-administrative authority.
- **Categories are heuristic.** A keyword/regex classifier over Polish
  free-text descriptions — some records land in `inne` (other) or are
  misclassified.
- **Coverage: Łódzkie only.** Counts reflect geocoded applications, not all
  filings nationwide.
- **Sample in the repo.** The public demo ships every 10th record (20,000
  features); the full 203,525-feature export is not published here.

## Data source & licence

- Source data: **GUNB — Rejestr Wniosków o Pozwolenie na Budowę (RWDZ)**,
  <https://gunb.gov.pl> / <https://e-budownictwo.gunb.gov.pl>.
- Official daily export: per-voivodeship CSV ZIPs at <https://wyszukiwarka.gunb.gov.pl/pobranie.html> (`wynik_lodzkie.zip`, updated nightly, data from 2016) — the dataset here predates that cut-off (2014+) and can be refreshed incrementally from it.
- Cadastral parcels: **GUGiK ULDK API** (<https://uldk.gugik.pl>), address
  fallback via OpenStreetMap **Nominatim**.
- **Data licence: TBD** — to be confirmed before redistribution; see GUNB and
  GUGiK terms for the respective source layers.
- **Code licence: TBD** (no `LICENSE` file yet).
