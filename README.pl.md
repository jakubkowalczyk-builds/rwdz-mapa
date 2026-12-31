# RWDZ Mapa — pozwolenia na budowę na mapie

[English](README.md) | **Polski**

[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Mapbox GL JS](https://img.shields.io/badge/Mapbox_GL_JS-3-4264FB?logo=mapbox&logoColor=white)](https://docs.mapbox.com/mapbox-gl-js/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![PostGIS](https://img.shields.io/badge/PostGIS-3.3-336791?logo=postgis&logoColor=white)](https://postgis.net/)
[![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

Interaktywna mapa **203 525 wniosków o pozwolenie na budowę** złożonych w
województwie **łódzkim** w latach **2014–2026**, zbudowana na publicznym
rejestrze **GUNB RWDZ** (*Rejestr Wniosków o Pozwolenie na Budowę*).

Każdy punkt to jeden wniosek przypisany do działki ewidencyjnej, pokolorowany
według kategorii inwestycji (mieszkalne, sieci, usługowe, OZE itd.) i
filtrowany po latach. Całość — od przetwarzania danych po frontend — zrobiłem
**samodzielnie**: pipeline danych, geokodowanie, kategoryzator i aplikację,
którą widać poniżej.

![RWDZ Mapa — mapa cieplna wniosków o pozwolenie na budowę w województwie łódzkim](docs/screenshot-map.png)

![Przybliżenie na Łódź — punkt pozwolenia z popupem szczegółów](docs/screenshot-detail.png)

<sub>Po przybliżeniu mapa cieplna zamienia się w punkty; kliknięcie pokazuje numer wniosku, adres, opis inwestycji i datę wpływu.</sub>

> Repozytorium zawiera deterministyczną próbkę co dziesiątego rekordu
> (`rwdz-map/public/pozwolenia_probka.geojson`, 20 000 obiektów), żeby
> aplikacja działała bez pełnego zbioru — szczegóły w sekcji
> [Próbka danych](#próbka-danych).

## Co zbudowałem

Projekt end-to-end zrobiony solo — od surowego eksportu CSV z rejestru
publicznego do działającej aplikacji Next.js:

- **Pozyskanie i parsowanie danych** — oczyszczenie eksportu GUNB RWDZ
  (203 tys. wierszy, separator `;`), normalizacja adresów, dat i opisów oraz
  odtworzenie pełnych identyfikatorów działek (TERYT) z kolumn obrębu i
  numeru działki.
- **Geokodowanie z fallbackami** — przypisanie działek do współrzędnych przez
  API GUGiK ULDK, z kaskadowymi fallbackami (działka nadrzędna → środek
  obrębu → adres → środek miejscowości przez OpenStreetMap Nominatim), żeby
  nie tracić rekordów. Wynik: 203 525 zgeokodowanych punktów.
- **Kategoryzacja** — klasyfikator słownikowo-regexowy zamieniający swobodny
  opis inwestycji na sześć kategorii.
- **Eksport** — spłaszczenie wzbogaconej tabeli PostGIS do jednego GeoJSON,
  który przeglądarka pobiera i filtruje po stronie klienta.
- **Frontend** — pełnoekranowa mapa Mapbox GL: mapa cieplna przy oddaleniu,
  pojedyncze punkty przy przybliżeniu, przełączniki kategorii, suwak zakresu
  lat i popupy z numerem wniosku, lokalizacją, opisem i datą wpływu.

## Architektura

```
Eksport GUNB RWDZ (wynik_lodzkie.csv, 203 525 wierszy)
        │  scripts/load_data.py           parsowanie, normalizacja, identyfikatory TERYT
        ▼
PostgreSQL 15 + PostGIS 3.3                tabela: raw_gunb
        │  scripts/geocode.py             API GUGiK ULDK → centroid działki (geom)
        │  scripts/mass_geocode*.py       geokodowanie wsadowe
        │  scripts/rescue_geocode*.py     fallbacki: działka nadrzędna, środek obrębu,
        │                                 adres (Nominatim), środek miejscowości
        ▼
raw_gunb.geom (punkt)                      jeden punkt na wniosek
        │  scripts/kategoryzator.py       kategoryzacja regexowa
        │  scripts/export_geojson_2.py    kategorie + znaczniki czasu → jeden GeoJSON
        ▼
rwdz-map/public/pozwolenia_probka.geojson (próbka)  /  pełny eksport (niepubliczny)
        │  Next.js 16 + Mapbox GL JS 3    mapa cieplna + punkty + filtry + popupy
        ▼
przeglądarka (localhost:3000)
```

Skrypty pomocnicze: `sync_csv.py`, `sync_details.py`, `update_column.py`
dosynchronizowują kolumny z CSV do bazy; `analyze_inne.py` wypisuje
najczęstsze niedopasowane słowa (pomoc przy rozbudowie kategoryzatora);
`export_geojson.py` to pierwsza, minimalna wersja eksportu;
`tools/make_sample.py` odtwarza próbkę z pełnego eksportu.

Pipeline w Pythonie czyta `DATABASE_URL` ze środowiska i kończy się błędem,
jeśli go brakuje.

## Zbiór danych

| | |
|---|---|
| Rekordy | **203 525** zgeokodowanych wniosków |
| Lata | **2014–2026** (data wpływu) |
| Region | województwo **łódzkie** |
| Źródło | GUNB — Rejestr Wniosków o Pozwolenie na Budowę (RWDZ) |
| Geometria | punkt — centroid działki (zobacz [Ograniczenia](#ograniczenia)) |

**Kategorie inwestycji** (heurystyczny klasyfikator regexowy po opisie
inwestycji):

| Kategoria | Rekordy | Udział |
|---|---:|---:|
| Mieszkalne (`mieszkalne`) | 92 323 | 45,4% |
| Infrastruktura / sieci (`infrastruktura`) | 71 008 | 34,9% |
| Gospodarcze i garaże (`gospodarcze`) | 20 312 | 10,0% |
| Inne (`inne`) | 10 811 | 5,3% |
| Usługowe / przemysł (`usługowe`) | 8 165 | 4,0% |
| OZE (`oze`) | 906 | 0,4% |
| **Razem** | **203 525** | **100%** |

Kategorie wynikają z opisu, a nie z urzędowej klasyfikacji — traktuj je jako
warstwę analityczną, nie prawną.

### Próbka danych

Dołączony `pozwolenia_probka.geojson` zawiera **co dziesiąty** obiekt pełnego
eksportu (20 000 z 203 525). Możesz ją odtworzyć:

```bash
python3 tools/make_sample.py full.geojson rwdz-map/public/pozwolenia_probka.geojson
```

Pełny eksport nie jest publikowany w tym repozytorium.

## Stack technologiczny

| Warstwa | Narzędzia |
|---|---|
| Frontend | Next.js 16 (App Router, Turbopack), React 19, TypeScript 5, Tailwind CSS 4 |
| Mapa | Mapbox GL JS 3, podkład Mapbox Light, źródło GeoJSON, warstwy heatmapy i punktów, filtry `setFilter` |
| Pipeline danych | Python 3, pandas, SQLAlchemy, psycopg2, requests, tqdm |
| Baza | PostgreSQL 15 + PostGIS 3.3 (obraz `postgis/postgis:15-3.3`) |
| Geokodowanie | API GUGiK ULDK (działki), OpenStreetMap Nominatim (fallback adresowy) |
| Infrastruktura | Docker Compose (PostGIS, Adminer, frontend), Dockerfile Next.js standalone |

## Szybki start

Wymagania: Node.js 20+, Docker.

```bash
cp .env.example .env        # ustaw NEXT_PUBLIC_MAPBOX_TOKEN i POSTGRES_PASSWORD
docker compose up -d db     # PostGIS 15-3.3 na localhost:5433 (Adminer na :8078)

cd rwdz-map
npm ci
npm run dev                 # http://localhost:3000
```

Frontend czyta `NEXT_PUBLIC_MAPBOX_TOKEN` ze środowiska (lub z
`rwdz-map/.env.local`, gdy uruchamiasz `npm` bezpośrednio). Token
wystawisz za darmo na <https://account.mapbox.com/access-tokens/>. Bez tokenu
mapa się nie zainicjalizuje.

Aby uruchomić cały stack w Dockerze (`docker compose up --build`), główny
`.env` dostarcza hasło bazy i build-arg Mapboxa; frontend dostępny jest wtedy
pod <http://localhost:3002>.

Do pipeline'u w Pythonie zainstaluj `pandas`, `sqlalchemy`,
`psycopg2-binary`, `requests`, `tqdm` i ustaw `DATABASE_URL` (wzór w
`.env.example`).

## Struktura repozytorium

```
rwdz-map/          aplikacja Next.js 16 (Mapbox GL)
  app/                  page.tsx (mapa + filtry), layout.tsx, globals.css
  public/               próbka GeoJSON + statyczne zasoby
  Dockerfile
docker-compose.yml      PostGIS, Adminer, frontend
scripts/                pipeline danych w Pythonie (RWDZ CSV → GeoJSON)
tools/make_sample.py    odtwarzanie próbki z pełnego eksportu
docs/                   zrzuty ekranu do README
.env.example
```

## Ograniczenia

- **Przybliżona lokalizacja.** Punkty to centroidy działek, a przy braku
  działki — grubsze fallbacki (działka nadrzędna, środek obrębu, adres,
  środek miejscowości). To nie są obrysy budynków.
- **Charakter poglądowy.** To nie jest rejestr urzędowy — zawsze weryfikuj
  dane w właściwym organie architektoniczno-budowlanym.
- **Kategorie są heurystyczne.** Klasyfikator słownikowo-regexowy po polskim
  opisie — część rekordów trafia do `inne` lub jest błędnie zaklasyfikowana.
- **Zasięg: tylko łódzkie.** Liczby dotyczą zgeokodowanych wniosków, nie
  wszystkich złożonych w kraju.
- **Próbka w repo.** Publiczne demo zawiera co dziesiąty rekord (20 000
  obiektów); pełny eksport 203 525 obiektów nie jest tu publikowany.

## Źródło danych i licencja

- Dane źródłowe: **GUNB — Rejestr Wniosków o Pozwolenie na Budowę (RWDZ)**,
  <https://gunb.gov.pl> / <https://e-budownictwo.gunb.gov.pl>.
- Oficjalny dzienny eksport: ZIP-y CSV per województwo na <https://wyszukiwarka.gunb.gov.pl/pobranie.html> (`wynik_lodzkie.zip`, aktualizacja nocna, dane od 2016) — zbiór tutaj sięga 2014 i można go z niego odświeżać przyrostowo.
- Działki ewidencyjne: **API GUGiK ULDK** (<https://uldk.gugik.pl>), fallback
  adresowy przez OpenStreetMap **Nominatim**.
- **Licencja danych: TBD** — do potwierdzenia przed redystrybucją; sprawdź
  warunki GUNB i GUGiK dla poszczególnych warstw źródłowych.
- **Licencja kodu: TBD** (brak pliku `LICENSE`).
