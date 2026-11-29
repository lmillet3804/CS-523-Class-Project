"""Draw a blind sample of Dauphin Island locations to label by eye, beach or not.

    cd src/beach_method && ../../.venv/bin/python make_verification_sample.py

Writes to data/verification/ (git-ignored: eBird locations):
    dauphin_sample.geojson   what the reviewer sees: an ID, the pin, and an empty "label"
    dauphin_key.csv          what each rule said. DO NOT OPEN until labelling is finished.

Sampling: locations are grouped by the pattern of answers from three rules (keyword, shoreline within
200 m, mapped sand within 200 m), so that disagreements are well represented. Within each group half
are the busiest locations and half are drawn at random. IDs are shuffled. An existing sample is never
overwritten, so labels cannot be lost by rerunning this.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import _paths  # noqa: F401  (must come first: finds src/ and redirects outputs)
import sanderling_pipeline as sp
import shoreline_habitat as sh

N = 120
SEED = 1
OUT = sp.DATA_DIR / "verification"
RULES = ["keyword_beach", "shore_beach", "sand_beach"]


def allocate(sizes: pd.Series, n: int) -> pd.Series:
    """Share n as equally as possible between groups, none getting more than it holds."""
    take = pd.Series(0, index=sizes.index)
    while take.sum() < min(n, sizes.sum()):
        for group in take[take < sizes].sort_values().index:
            if take.sum() < n:
                take[group] += 1
    return take


def draw(loc: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    groups = {key: g.sort_values(["n_checklists", "locality_id"], ascending=[False, True])
              for key, g in loc.groupby(RULES)}
    take = allocate(pd.Series({k: len(g) for k, g in groups.items()}), n)
    picked = []
    for (key, group), k in zip(groups.items(), take):
        busiest = group.head((k + 1) // 2)
        rest = group.iloc[len(busiest):]
        random = rest.iloc[rng.choice(len(rest), size=k - len(busiest), replace=False)]
        for part, how in ((busiest, "busiest"), (random, "random")):
            picked.append(part.assign(picked_as=how, group_size=len(group)))
    out = pd.concat(picked)
    out = out.iloc[rng.permutation(len(out))].reset_index(drop=True)
    out.insert(0, "id", [f"D{i:03d}" for i in range(1, len(out) + 1)])
    return out


def main() -> None:
    sample_file, key_file = OUT / "dauphin_sample.geojson", OUT / "dauphin_key.csv"
    if sample_file.exists():
        raise SystemExit(f"{sample_file} already exists; move it away first if you really want a new sample")

    loc = sh.localities("dauphin")
    loc["keyword_beach"] = loc["habitat_class"] == "beach"
    loc["shore_beach"] = loc["shore_m"] <= sh.BUFFER_M
    loc["sand_beach"] = loc["sand_m"] <= sh.BUFFER_M
    s = draw(loc, N, SEED)

    OUT.mkdir(parents=True, exist_ok=True)
    features = [{"type": "Feature",
                 "geometry": {"type": "Point", "coordinates": [round(r.lon, 6), round(r.lat, 6)]},
                 "properties": {"id": r.id, "label": "", "comment": "", "marker-color": "#e0007a"}}
                for r in s.itertuples()]
    sample_file.write_text(json.dumps({"type": "FeatureCollection", "features": features}, indent=1))
    s[["id", "locality_id", "locality", "lat", "lon", "n_checklists", *RULES, "shore_m", "sand_m",
       "picked_as", "group_size"]].to_csv(key_file, index=False)
    print(f"{len(s)} of {len(loc)} locations; they hold {s.n_checklists.sum() / loc.n_checklists.sum():.0%} "
          f"of all checklists\nwritten to {OUT}")


if __name__ == "__main__":
    main()
