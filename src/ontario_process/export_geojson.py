"""Export each Ontario site's box and checklist locations for visual checking in geojson.io.

    cd src && ../.venv/bin/python -m ontario_process.export_geojson

Run notebook 05 (or build_site) first. Writes data/northern/geojson/ (git-ignored: eBird locations).
Blue marker = classed as beach, grey = not beach. Click a marker for its name and checklist count.
"""
from __future__ import annotations

import json

import duckdb
import pandas as pd

from .build import OUT_DIR
from .sites import SITES, Site


def box_feature(site: Site) -> dict:
    (south, north), (west, east) = site.lat, site.lon
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]   # lon, lat
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {"name": f"{site.label} box", "stroke": "#e0007a", "stroke-width": 3, "fill-opacity": 0.03}}


def point_features(localities: pd.DataFrame) -> list[dict]:
    return [{"type": "Feature",
             "geometry": {"type": "Point", "coordinates": [round(r.lon, 6), round(r.lat, 6)]},
             "properties": {"name": r.locality, "habitat_class": r.habitat_class, "zone": r.zone,
                            "checklists": int(r.n_checklists), "locality_id": r.locality_id,
                            "marker-color": "#257de0" if r.habitat_class == "beach" else "#9a9a9a",
                            "marker-size": "medium" if r.habitat_class == "beach" else "small"}}
            for r in localities.itertuples()]


def write(path, features) -> None:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))


def main() -> None:
    out = OUT_DIR / "geojson"
    out.mkdir(parents=True, exist_ok=True)
    for site in SITES:
        with duckdb.connect(str(OUT_DIR / f"{site.name}.duckdb"), read_only=True) as con:
            loc = con.execute("SELECT * FROM locality_habitat").df()
        write(out / f"{site.name}.geojson", [box_feature(site), *point_features(loc)])
        print(f"{site.name}: {len(loc)} locations, {(loc.habitat_class == 'beach').sum()} classed as beach")
    write(out / "all_site_boxes.geojson", [box_feature(s) for s in SITES])
    print(f"written to {out}")


if __name__ == "__main__":
    main()
