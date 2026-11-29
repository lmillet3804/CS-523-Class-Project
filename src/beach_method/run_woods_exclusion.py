"""Winter trend with every location inside the hand-drawn woods polygon removed (Dauphin Island).

    cd src/beach_method && ../../.venv/bin/python run_woods_exclusion.py

Polygon: src/beach_method/reference/dauphin_island_woods.geojson (drawn in geojson.io).
Writes results/sanderling/beach_method/woods_exclusion_inside.csv (locations removed) and woods_exclusion_trends.csv.
"""
from __future__ import annotations

import json
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from multiprocessing import Pool

import numpy as np
import pandas as pd

import _paths  # noqa: F401  (must come first: finds src/ and redirects outputs)
import trend_pipeline as sp
import shoreline_habitat as sh
import habitat_review as hr
from ontario_process import analysis as an

B = int(os.getenv("TREND_B", 200))
POLYGON = _paths.HERE / "reference" / "dauphin_island_woods.geojson"


def inside_woods(loc: pd.DataFrame) -> pd.Series:
    rings = [np.array(ring) for f in json.loads(POLYGON.read_text())["features"]
             for ring in f["geometry"]["coordinates"]]
    return pd.Series(sh.distance_to(loc["lon"], loc["lat"], [rings], areas=True) == 0, index=loc.index)


def versions(df, loc, woods):
    """(name, checklist table, habitat filter); every table has the woods locations removed."""
    keep = df["locality_id"].isin(set(loc.loc[~woods, "locality_id"]))
    out = [("no beach filter, woods removed", df[keep], None)]
    for rule in ("keyword", "shore 200 m", "sand 200 m"):
        d = hr.relabelled("dauphin", df, loc, hr.beach_mask(loc, rule))
        out.append((f"{rule}, woods removed", d[d["locality_id"].isin(set(loc.loc[~woods, "locality_id"]))], "beach"))
    return out


def _job(name):
    df, loc = sp.load_species("sanderling"), sh.localities("dauphin")
    d, habitat = next((d, h) for n, d, h in versions(df, loc, inside_woods(loc)) if n == name)
    info, _ = an.run_site(d, "winter", B=B, habitat=habitat)
    print(name, f"{info.get('pct_per_year', float('nan')):+.1f}", flush=True)
    return {"version": name, **info}


def main() -> None:
    df, loc = sp.load_species("sanderling"), sh.localities("dauphin")
    woods = inside_woods(loc)
    w = df[df["season"] == "winter"]["locality_id"].value_counts()
    ins = loc[woods].assign(winter_checklists=lambda x: x["locality_id"].map(w).fillna(0).astype(int),
                            winter_sanderling_rate=lambda x: x["locality_id"].map(
                                df[df["season"] == "winter"].groupby("locality_id")["detected"].mean()))
    ins = ins.sort_values("winter_checklists", ascending=False)
    sp.save_csv(ins[["locality_id", "locality", "locality_type", "habitat_class", "winter_checklists",
                     "winter_sanderling_rate", "shore_m", "sand_m"]], "woods_exclusion_inside.csv")
    print(f"{woods.sum()} locations inside the woods polygon, {ins.winter_checklists.sum()} winter checklists")
    print(ins.head(15)[["locality", "habitat_class", "winter_checklists", "winter_sanderling_rate"]].round(2).to_string())
    names = [n for n, _, _ in versions(df, loc, woods)]
    with Pool(int(os.getenv("WORKERS", 4))) as pool:
        rows = pool.map(_job, names, chunksize=1)
    sp.save_csv(pd.DataFrame(rows), "woods_exclusion_trends.csv")


if __name__ == "__main__":
    main()
