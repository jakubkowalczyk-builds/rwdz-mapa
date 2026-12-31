#!/usr/bin/env python3
"""Create a deterministic sample of a GeoJSON FeatureCollection.

The full RWDZ export (~203,525 features) is not distributed with this repo.
This tool reproduces the bundled sample from that full file.

Usage:
    python3 tools/make_sample.py full.geojson rwdz-map/public/pozwolenia_probka.geojson
    python3 tools/make_sample.py full.geojson out.geojson --step 10 --limit 20000
"""

import argparse
import json


def sample(in_path: str, out_path: str, step: int, limit: int | None) -> int:
    with open(in_path, encoding="utf-8") as f:
        data = json.load(f)

    features = data.get("features", [])
    picked = features[::step]
    if limit is not None:
        picked = picked[:limit]

    out = {"type": "FeatureCollection", "features": picked}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)

    return len(picked)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", help="full GeoJSON FeatureCollection")
    p.add_argument("output", help="destination sample GeoJSON")
    p.add_argument("--step", type=int, default=10, help="keep every Nth feature (default: 10)")
    p.add_argument("--limit", type=int, default=20000, help="max features in the sample (default: 20000)")
    args = p.parse_args()

    n = sample(args.input, args.output, args.step, args.limit)
    print(f"Sampled {n} features -> {args.output}")


if __name__ == "__main__":
    main()
