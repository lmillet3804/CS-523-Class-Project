"""Run the shared pipeline on a site, and test how the answer depends on sample size."""
from __future__ import annotations

import numpy as np
import pandas as pd

import sanderling_pipeline as sp

from .build import OUT_DIR

MIN_CHECKLISTS = 30                     # per season-year, as in notebook 02
SPEC = sp.Spec("full")                  # notebook 02's model: 2 per stratum, observer bootstrap


def load_site(name: str) -> pd.DataFrame:
    return sp.load_table("checklists", OUT_DIR / f"{name}.duckdb")


def load_dauphin() -> pd.DataFrame:
    """Notebook 01's Dauphin Island table with tide switched off, to match the northern model."""
    return sp.load_table("checklists").assign(tide_m=0.0)


def _prepared(df: pd.DataFrame, season: str, habitat: str | None) -> pd.DataFrame:
    d = sp.apply_filters(df, sp.Filters(season=season, habitat=habitat))
    if d.empty:
        return d
    d, _ = sp.keep_estimable_years(d, MIN_CHECKLISTS, season)
    return sp.prepare(d, SPEC.terms) if len(d) else d


def run_site(df: pd.DataFrame, season: str, B: int = 100, habitat: str | None = "beach", seed: int = 1):
    """Return (summary dict, annual index DataFrame). A site that cannot be fitted gets a `note`."""
    d = _prepared(df, season, habitat)
    info = {"season": season, "habitat": habitat or "all", "checklists": len(d),
            "detections": int(d["detected"].sum()) if len(d) else 0,
            "years": d["season_year"].nunique() if len(d) else 0}
    if info["years"] < 4:
        return {**info, "note": "fewer than 4 usable years"}, pd.DataFrame()

    idx, trends, failed = sp.run_draws(d, SPEC, B=B, seed=seed, progress=False)
    if idx.empty or not (trends["draw"] == 0).any():
        return {**info, "note": "model could not be fitted"}, pd.DataFrame()
    annual, summary = sp.summarize(idx, trends)
    _, naive, _ = sp.run_draws(d, kind="mean", B=0, progress=False)
    info.update(summary, failed_draws=failed, years_fitted=len(annual),
                first_year=int(annual["season_year"].min()), last_year=int(annual["season_year"].max()),
                naive_mean_pct=float(naive["pct_per_year"].iloc[0]) if len(naive) else np.nan)
    info["note"] = "fewer than 8 years: unreliable" if len(annual) < 8 else ""
    return info, annual


def sample_size_experiment(df: pd.DataFrame, season: str, fractions=(1.0, 0.5, 0.25, 0.1), reps: int = 40,
                           habitat: str | None = "beach", seed: int = 1) -> pd.DataFrame:
    """Refit on random subsets of one site's checklists, so only sample size changes.

    Years are chosen once on the full data; a smaller sample may then lose years it cannot estimate,
    which is part of what is being measured. One row per fraction and repeat.
    """
    d = _prepared(df, season, habitat)
    rows = []
    for frac in fractions:
        for rep in range(reps):
            rng = np.random.default_rng([seed, rep, int(frac * 1000)])
            sub = d.iloc[rng.choice(len(d), size=int(round(frac * len(d))), replace=False)]
            idx, trends, _ = sp.run_draws(sub, SPEC, B=0, seed=seed + rep, progress=False)
            ok = len(trends) > 0
            rows.append({"fraction": frac, "rep": rep, "checklists": len(sub),
                         "years_fitted": idx["season_year"].nunique() if ok else 0,
                         "pct_per_year": float(trends["pct_per_year"].iloc[0]) if ok else np.nan})
    return pd.DataFrame(rows)
