"""Compute what the habitat-rules report needs (slow: about 20-30 minutes at B=200), Dauphin Island only.

    cd src/beach_method && ../../.venv/bin/python habitat_report_data.py

Writes results/sanderling/beach_method/report_habitat_*.csv; make_habitat_report.py turns them into the PDF.
"""
from __future__ import annotations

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
SEASONS = ("winter", "fall")
PARTS = "report_habitat_parts"          # one file per fit; a rerun skips fits already done


def rule_masks(loc: pd.DataFrame) -> dict:
    kw = hr.beach_mask(loc, "keyword")
    return {"keyword (default)": kw,
            "sand 200 m": hr.beach_mask(loc, "sand 200 m"),
            "shore 100 m": hr.beach_mask(loc, "shore 100 m"),
            "shore 200 m": hr.beach_mask(loc, "shore 200 m"),
            "shore 400 m": hr.beach_mask(loc, "shore 400 m"),
            "all rules agree": kw & hr.beach_mask(loc, "sand 200 m") & hr.beach_mask(loc, "shore 100 m")}


def datasets(df, loc, season):
    """(rule name, checklist table, habitat filter) for every version compared."""
    out = []
    for rule, m in rule_masks(loc).items():
        out.append((rule, hr.relabelled("dauphin", df, loc, m), "beach"))
    out.append(("no beach filter", df, None))
    if season == "fall":
        out = [(r, d.assign(tide_m=0.0), h) for r, d, h in out]
    return out


def yearly_raw(d: pd.DataFrame, season: str, habitat) -> pd.DataFrame:
    p = an._prepared(d, season, habitat)
    return p.groupby("season_year").agg(checklists=("detected", "size"), sanderling_rate=("detected", "mean"),
                                        mean_count=("count", "mean")).reset_index()


def drop_one_year(d: pd.DataFrame, season: str, habitat, seeds=range(1, 6)) -> pd.DataFrame:
    """Trend with each year left out in turn (mean of 5 subsampling seeds)."""
    p = an._prepared(d, season, habitat)
    rows = []
    for y in [None, *sorted(p["season_year"].unique())]:
        sub = p if y is None else p[p["season_year"] != y]
        v = [sp.run_draws(sub, an.SPEC, B=0, seed=s, progress=False)[1] for s in seeds]
        v = [t["pct_per_year"].iloc[0] for t in v if len(t)]
        rows.append({"dropped": "none" if y is None else int(y), "pct_per_year": np.mean(v) if v else np.nan})
    return pd.DataFrame(rows)


def _job(args):
    season, rule = args
    df, loc = sp.load_species("sanderling"), sh.localities("dauphin")
    d, habitat = next((d, h) for r, d, h in datasets(df, loc, season) if r == rule)
    info, ann = an.run_site(d, season, B=B, habitat=habitat)
    out = {"summary": pd.DataFrame([{"rule": rule, **info}]), "annual": ann.assign(rule=rule, season=season),
           "raw": yearly_raw(d, season, habitat).assign(rule=rule, season=season)}
    if season == "winter" and rule in ("keyword (default)", "sand 200 m", "shore 200 m", "no beach filter"):
        out["drops"] = drop_one_year(d, season, habitat).assign(rule=rule)
    tag = f"{season}_{rule}".replace(" ", "_").replace("(", "").replace(")", "")
    for k, v in out.items():                      # saved at once, so a later failure loses nothing
        sp.save_csv(v, f"{tag}_{k}.csv", subdir=PARTS)
    print(season, rule, f"{info.get('pct_per_year', float('nan')):+.1f}", flush=True)


def pin_summary(df, loc) -> pd.DataFrame:
    """Where each rule's winter beach checklists come from: shared hotspots vs personal locations."""
    w = an._prepared(df, "winter", None)
    rows = []
    for rule, m in rule_masks(loc).items():
        s = w[w["locality_id"].isin(set(loc.loc[m, "locality_id"]))]
        rows.append({"rule": rule, "winter_checklists": len(s),
                     "at_hotspots": float((s["locality_type"] == "H").mean()),
                     "hotspots_used": s.loc[s["locality_type"] == "H", "locality_id"].nunique(),
                     "personal_locations_used": s.loc[s["locality_type"] == "P", "locality_id"].nunique()})
    return pd.DataFrame(rows)


def main() -> None:
    df, loc = sp.load_species("sanderling"), sh.localities("dauphin")
    sp.save_csv(pin_summary(df, loc), "report_habitat_pins.csv")
    jobs = [(season, rule) for season in SEASONS for rule, _, _ in datasets(df, loc, season)]
    done = {p.name for p in (sp.RESULTS_DIR / PARTS).glob("*_summary.csv")} if (sp.RESULTS_DIR / PARTS).exists() else set()
    todo = [j for j in jobs if f"{j[0]}_{j[1]}".replace(" ", "_").replace("(", "").replace(")", "") + "_summary.csv" not in done]
    with Pool(int(os.getenv("WORKERS", 4))) as pool:
        pool.map(_job, todo, chunksize=1)
    parts = sp.RESULTS_DIR / PARTS
    for k, name in [("summary", "trends"), ("annual", "annual"), ("raw", "raw_yearly"), ("drops", "drop_one_year")]:
        sp.save_csv(pd.concat([pd.read_csv(p) for p in sorted(parts.glob(f"*_{k}.csv"))], ignore_index=True),
                    f"report_habitat_{name}.csv")


if __name__ == "__main__":
    main()
