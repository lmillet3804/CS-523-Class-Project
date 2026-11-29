"""Label locations as beach by distance to the shoreline mapped in OpenStreetMap. Used by notebook 03 and src/beach_method/.

Main rule ("shore"): a location is 'beach' if its pin is within BUFFER_M of the mapped shoreline of
open water: natural=coastline at Dauphin Island, the edge of Lake Ontario / Lake Erie in Ontario.
Harbours, ponds and marsh channels that OSM maps as separate water bodies do not count.

Comparison rule ("sand"): inside or within BUFFER_M of an area tagged natural=beach, sand or shoal
(golf-course sand excluded). This was the first choice, but OSM maps very few beach areas at
Presqu'ile and Rondeau, so it is not the main rule. That was decided from map coverage, before any
trend was computed. Nothing about Sanderlings, or location names, enters either rule.

Limits: a shoreline is not necessarily a beach (it includes seawalls, rocks and marsh edges), and a
location is one pin although a travelling checklist may cover several kilometres.

Map data (c) OpenStreetMap contributors, ODbL, https://www.openstreetmap.org/copyright
Downloads are cached in data/osm/ so a rerun uses the same map; delete a file to refresh it.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

import sanderling_pipeline as sp
from ontario_process.sites import SITES, assign_zones

OSM_DIR = sp.DATA_DIR / "osm"
OVERPASS = "https://overpass-api.de/api/interpreter"
BUFFER_M = 200
CHECK_BUFFERS = (100, 400)
PAD = 0.01                                  # degrees added around each box when downloading

# name -> (south, west, north, east)
BOXES = {"dauphin": (30.20, -88.36, 30.29, -88.05),
         **{s.name: (s.lat[0], s.lon[0], s.lat[1], s.lon[1]) for s in SITES}}


def _query(name: str, layer: str) -> str:
    s, w, n, e = BOXES[name]
    box = f"{s - PAD:.4f},{w - PAD:.4f},{n + PAD:.4f},{e + PAD:.4f}"
    if layer == "sand":
        tag = '["natural"~"^(beach|sand|shoal)$"]'
        body = f"(way{tag}({box});relation{tag}({box}););"
    elif name == "dauphin":
        body = f'way["natural"="coastline"]({box});'
    else:
        body = f'rel["natural"="water"]["name"~"Lake Ontario|Lake Erie"];way(r)({box});'
    return f"[out:json][timeout:180];{body}out geom;"


def fetch(name: str, layer: str) -> dict:
    cache = OSM_DIR / f"{name}_{layer}.json"
    if not cache.exists():
        req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": _query(name, layer)}).encode(),
                                     headers={"User-Agent": "class-project-script"})
        with urllib.request.urlopen(req, timeout=300) as r:
            body = r.read()
        assert "remark" not in json.loads(body), "Overpass returned an incomplete result; try again"
        OSM_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(body)
    return json.loads(cache.read_text())


def shapes(name: str, layer: str) -> list[list[np.ndarray]]:
    """One entry per mapped feature: its line(s) as arrays of (lon, lat)."""
    out = []
    for el in fetch(name, layer)["elements"]:
        if "golf" in el.get("tags", {}):
            continue
        parts = [el] if el["type"] == "way" else [m for m in el["members"] if m["type"] == "way"]
        lines = [np.array([(p["lon"], p["lat"]) for p in part["geometry"] if p]) for part in parts]
        out.append([line for line in lines if len(line) > 1])
    assert out, f"no {layer} features for {name}"
    return out


def distance_to(lon, lat, features, areas: bool) -> np.ndarray:
    """Metres from each point to the nearest mapped feature (0 inside one, when they are areas). Flat-earth projection,
    accurate to well under 1% over the few kilometres involved."""
    lat0 = float(np.mean(lat))
    scale = np.array([111_320 * np.cos(np.radians(lat0)), 110_540])
    pts = np.column_stack([lon, lat]) * scale
    best = np.full(len(pts), np.inf)
    for lines in features:
        a = np.vstack([line[:-1] for line in lines]) * scale
        b = np.vstack([line[1:] for line in lines]) * scale
        ab = b - a
        length2 = np.maximum((ab**2).sum(1), 1e-9)
        for i, p in enumerate(pts):
            t = np.clip(((p - a) * ab).sum(1) / length2, 0, 1)
            d = np.sqrt(((a + t[:, None] * ab - p) ** 2).sum(1)).min()
            # even-odd rule over all the feature's segments: works for rings split into pieces and for holes
            cross = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
            x = a[cross, 0] + (p[1] - a[cross, 1]) / ab[cross, 1] * ab[cross, 0]
            if areas and (x > p[0]).sum() % 2:
                d = 0.0
            best[i] = min(best[i], d)
    return best


def localities(name: str) -> pd.DataFrame:
    """Location table (with the keyword labels) written by notebook 01 or 05."""
    db = sp.SAND_DB if name == "dauphin" else sp.DATA_DIR / "northern" / f"{name}.duckdb"
    loc = sp.load_table("locality_habitat", db)
    loc["shore_m"] = distance_to(loc["lon"], loc["lat"], shapes(name, "shore"), areas=False)
    loc["sand_m"] = distance_to(loc["lon"], loc["lat"], shapes(name, "sand"), areas=True)
    return loc


def _dauphin_zone(r) -> str:
    """Notebook 01's zone rule for beach locations."""
    n = (r.locality or "").lower()
    if "pelican island" in n or "pelican bay" in n or "pelican peninsula" in n:
        return "pelican_island"
    return "west_end_beach" if r.lon < -88.18 else "east_end_beach" if r.lon >= -88.10 else "central_beach"


def osm_labels(name: str, loc: pd.DataFrame, buffer_m: float = BUFFER_M, layer: str = "shore") -> pd.DataFrame:
    """locality_id, habitat_class, zone under the map rule. Zones are built the same way as before."""
    return labels_from_mask(name, loc, loc[f"{layer}_m"] <= buffer_m)


def labels_from_mask(name: str, loc: pd.DataFrame, beach: pd.Series) -> pd.DataFrame:
    """locality_id, habitat_class, zone for any True/False 'is beach' column, zoned as in notebooks 01 and 05."""
    new = loc.copy()
    beach = pd.Series(np.asarray(beach, bool), index=new.index)
    if name != "dauphin":
        new = assign_zones(new, beach)
    else:
        new.loc[~beach & (loc["habitat_class"] == "beach"), "zone"] = "unclassified"
        new.loc[beach, "zone"] = new[beach].apply(_dauphin_zone, axis=1)
        new["habitat_class"] = np.where(beach, "beach", "other")
    return new[["locality_id", "habitat_class", "zone"]]


def relabel(df: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Checklist table with its habitat_class and zone replaced."""
    out = df.drop(columns=["habitat_class", "zone"]).merge(labels, on="locality_id", how="left", validate="m:1")
    assert out["habitat_class"].notna().all()
    return out


def check_geojson(name: str, loc: pd.DataFrame) -> None:
    """Shoreline (pink), mapped sand (yellow) and location markers, for checking in geojson.io.
    Green = beach by keyword and shoreline rule, blue = shoreline only, orange = keyword only.
    Contains eBird locations."""
    features = [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": line.round(6).tolist()},
                 "properties": {"stroke": colour, "stroke-width": 2}}
                for layer, colour in (("shore", "#e0007a"), ("sand", "#e6b800"))
                for lines in shapes(name, layer) for line in lines]
    for r in loc.itertuples():
        keyword, mapped = r.habitat_class == "beach", r.shore_m <= BUFFER_M
        if not (keyword or mapped):
            continue
        colour = "#00a86b" if keyword and mapped else "#257de0" if mapped else "#f47230"
        features.append({"type": "Feature",
                         "geometry": {"type": "Point", "coordinates": [round(r.lon, 6), round(r.lat, 6)]},
                         "properties": {"name": r.locality, "metres_to_shore": round(r.shore_m), "metres_to_mapped_sand": round(r.sand_m),
                                        "keyword_beach": keyword, "shore_beach": mapped, "marker-color": colour,
                                        "marker-size": "small"}})
    (OSM_DIR / f"{name}_check.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}))
