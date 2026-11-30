"""Notebook 03's bias ladder (N0 ... M6) for any season, with the draws spread over processes.

Notebook 03 runs the ladder for the profile's season only (winter for every current profile) and
saves it as stage3_step_*.csv. This script builds the identical steps for another season, e.g.

    python src/season_ladder.py --season spring --jobs 8

and writes results/<species>/stage3_<season>_step_summary.csv, ..._step_annual_index.csv and
..._step_meta.json. Every step uses the same seeds and functions as notebook 03 (`run_draws` with
seed 1; draw 0 = full data, draw b = default_rng([1, b])), so a run with --season winter reproduces
the notebook's stage3_step_summary.csv exactly (--check compares against it).

Steps (as in notebook 03; N3 and N4 only when the profile keeps one habitat / drops surveys):
    N0 total count, all records    N1 mean per complete checklist    N2 + effort caps
    N3 + habitat only              N4 + no structured surveys
    M1 hurdle model, year only     M2 + effort    M3 + day of season, zone
    M4 + start time, weekend, tide M5 + observer skill    M6 + stratified subsampling

Needs data/dauphin_island.duckdb (checklist-level, never commit it or the work file below).
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trend_pipeline as sp  # noqa: E402

SEED = 1
K = 2  # stratified subsample size, as in notebook 03


def build_steps(species: str, season: str):
    """The step list of notebook 03 (cells 3, 5 and 7), for `season` instead of the profile's."""
    P = replace(sp.use_species(species), season=season)
    BASE = sp.Filters(season=P.season, habitat=P.habitat, max_duration=300, max_distance=5, max_observers=10,
                      protocols=("P21", "P22"), exclude_structured=P.structured, exclude_cbc_day=True)
    FULL_TERMS = P.terms

    allc = sp.load_species(P)
    records = sp.load_records(P)
    final, _ = sp.keep_estimable_years(sp.apply_filters(allc, BASE), P.min_checklists, season=P.season)
    YEARS = sorted(final["season_year"].unique())
    model_df = sp.prepare(final, FULL_TERMS)

    def in_years(d):
        return d[d["season_year"].isin(YEARS)]

    season_records = in_years(records[records["season"] == P.season])
    loose = sp.Filters(season=P.season, habitat=None, max_duration=None, max_distance=None, max_observers=None,
                       protocols=None, exclude_structured=False, exclude_cbc_day=False)
    f_effort = replace(loose, max_duration=300, max_distance=5, max_observers=10, protocols=("P21", "P22"))
    f_habitat = replace(f_effort, habitat=P.habitat)
    habitat_name = P.habitat if isinstance(P.habitat, str) else " + ".join(P.habitat or ())

    def spec(name, terms, k=None):
        return sp.Spec(name=name, terms=terms, k=k, observer_boot=True, std_zone=P.std_zone)

    def upto(*groups):
        return tuple(t for t in FULL_TERMS if t in groups)

    steps = [
        ("N0", "all records, total count", season_records, dict(kind="sum")),
        ("N1", "mean per complete checklist", in_years(sp.apply_filters(allc, loose)), dict(kind="mean")),
        ("N2", "+ effort caps", in_years(sp.apply_filters(allc, f_effort)), dict(kind="mean")),
    ]
    if P.habitat:
        steps.append(("N3", f"+ {habitat_name} only", in_years(sp.apply_filters(allc, f_habitat)), dict(kind="mean")))
    if P.structured:
        steps.append(("N4", "+ no structured surveys", model_df, dict(kind="mean")))
    detect_label = "+ start time, weekend" + (", tide" if "tide" in FULL_TERMS else "")
    steps += [
        ("M1", "hurdle model, year only", model_df, dict(spec=spec("M1", ()))),
        ("M2", "+ effort covariates", model_df, dict(spec=spec("M2", upto("effort")))),
        ("M3", "+ season day, zone", model_df, dict(spec=spec("M3", upto("effort", "season", "habitat")))),
        ("M4", detect_label, model_df, dict(spec=spec("M4", upto("effort", "season", "habitat", "detect", "tide")))),
        ("M5", "+ observer skill", model_df, dict(spec=spec("M5", FULL_TERMS))),
        ("M6", "+ stratified subsampling (full)", model_df, dict(spec=spec("M6", FULL_TERMS, K))),
    ]
    # the fixed row order run_draws uses, so a seed picks the same rows everywhere
    steps = [(c, l, d.sort_values("checklist_id", kind="stable").reset_index(drop=True) if "checklist_id" in d else d, e)
             for c, l, d, e in steps]
    return steps, [int(y) for y in YEARS]


# ---- one draw, exactly as sp.run_draws does it ------------------------------------------------
_STEPS: dict = {}


def _init(work: str) -> None:
    with open(work, "rb") as f:
        for code, label, data, est in pickle.load(f)["steps"]:
            _STEPS[code] = (data, est)
    os.environ.setdefault("OMP_NUM_THREADS", "1")


def _draw(task):
    code, b = task
    df, est = _STEPS[code]
    spec, kind = est.get("spec"), est.get("kind")
    rng = np.random.default_rng([SEED, b])
    if b == 0:
        d = df
        if spec is not None and spec.k:
            d = sp.stratified_subsample(d, rng, spec.k, spec.strata)
        idx = sp.fit_year_index(d, spec.terms, spec.std_zone) if spec is not None else sp.simple_index(d, kind)
    else:
        idx = sp._one_draw(df, spec, kind, rng)
    if idx is None or (idx["index"] <= 0).any():
        return code, b, None
    return code, b, idx.assign(draw=b)


def run(work: Path, out: Path, season: str, B: int, jobs: int) -> pd.DataFrame:
    with open(work, "rb") as f:
        w = pickle.load(f)
    tasks = [(code, b) for code, *_ in w["steps"] for b in range(B + 1)]
    # longest jobs first (model steps), so the pool stays busy to the end
    tasks.sort(key=lambda t: (not t[0].startswith("M"), t[0] != "M6"))
    t0 = time.perf_counter()
    if jobs > 1:
        with ProcessPoolExecutor(jobs, initializer=_init, initargs=(str(work),)) as ex:
            results = list(ex.map(_draw, tasks, chunksize=1))
    else:
        _init(str(work))
        results = [_draw(t) for t in tasks]
    elapsed = time.perf_counter() - t0

    summ_rows, ann_rows, step_draws = [], [], {}
    for code, label, data, _ in w["steps"]:
        idx = sorted((r for c, _, r in results if c == code and r is not None), key=lambda d: d["draw"].iloc[0])
        failed = sum(1 for c, b, r in results if c == code and b > 0 and r is None)
        if idx:
            index_draws = pd.concat(idx, ignore_index=True)
            tr = pd.DataFrame({"draw": [d["draw"].iloc[0] for d in idx],
                               "pct_per_year": [100 * sp.trend_from_index(d) for d in idx]})
        else:
            index_draws, tr = pd.DataFrame(), pd.DataFrame()
        ann, s = sp.summarize(index_draws, tr)
        summ_rows.append({"step": code, "label": label, "rows": len(data), **s, "failed_draws": failed})
        ann_rows.append(ann.assign(step=code))
        step_draws[code] = tr.set_index("draw")["pct_per_year"] if len(tr) else pd.Series(dtype=float)
    steps = pd.DataFrame(summ_rows)
    steps["point_is_median"] = steps["point_is_median"].astype(bool)
    steps["change_vs_previous"] = steps["pct_per_year"].diff()

    # notebook 03 section 5: paired interval on each step's change
    def paired_change(cur, prev):
        d = (step_draws[cur] - step_draws[prev]).dropna()
        d = d[d.index > 0]
        return (d.quantile(0.025), d.quantile(0.975)) if len(d) >= 10 else (np.nan, np.nan)
    ch = [paired_change(c, p) for p, c in zip(steps["step"][:-1], steps["step"][1:])]
    steps["change_lo"] = [np.nan] + [c[0] for c in ch]
    steps["change_hi"] = [np.nan] + [c[1] for c in ch]
    steps["change_excludes_0"] = (steps["change_lo"] > 0) | (steps["change_hi"] < 0)

    out.mkdir(parents=True, exist_ok=True)
    stem = f"stage3_{season}_step"
    steps.to_csv(out / f"{stem}_summary.csv", index=False)
    pd.concat(ann_rows, ignore_index=True).to_csv(out / f"{stem}_annual_index.csv", index=False)
    meta = {"species": w["species"], "season": season, "years": w["years"], "B": B, "seed": SEED, "jobs": jobs,
            "draw_seconds": round(elapsed, 1), "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (out / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2))
    cols = ["step", "label", "rows", "pct_per_year", "ci_lo", "ci_hi", "change_vs_previous", "failed_draws"]
    print(steps[cols].round(2).to_string(index=False))
    print(f"{len(tasks)} draws on {jobs} process(es) in {elapsed:.1f} s; wrote {stem}_* to {out}")
    return steps


def check(steps: pd.DataFrame, species: str) -> bool:
    """Compare a winter run with notebook 03's saved ladder."""
    ref = pd.read_csv(sp.RESULTS_ROOT / sp._profile(species).slug / "stage3_step_summary.csv")
    cols = ["pct_per_year", "ci_lo", "ci_hi", "change_lo", "change_hi"]
    diff = (steps.set_index("step")[cols] - ref.set_index("step")[cols]).abs().max().max()
    print(f"max |difference| vs notebook 03 stage3_step_summary.csv: {diff:.2e}")
    return bool(diff < 1e-6)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", nargs="?", default="all", choices=["all", "prepare", "draws"])
    ap.add_argument("--species", default="sanderling")
    ap.add_argument("--season", default="spring", choices=list(sp.SEASON_MONTHS))
    ap.add_argument("--B", type=int, default=int(os.getenv("TREND_B_STEP", 60)),
                    help="draws per step (notebook 03 default 60)")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--work", type=Path, help="work file holding the step data (default data/<season>_ladder.pkl)")
    ap.add_argument("--out", type=Path, help="results folder (default results/<species>/)")
    ap.add_argument("--check", action="store_true", help="compare with notebook 03's winter ladder")
    a = ap.parse_args(argv)
    work = a.work or sp.DATA_DIR / f"{a.season}_ladder.pkl"
    if a.mode in ("all", "prepare"):
        steps, years = build_steps(a.species, a.season)
        work.parent.mkdir(parents=True, exist_ok=True)
        with open(work, "wb") as f:
            pickle.dump({"species": a.species, "years": years, "steps": steps}, f)
        print(f"{a.season}: years {years[0]}-{years[-1]} ({len(years)}); "
              + ", ".join(f"{c} {len(d):,}" for c, _, d, _ in steps) + f"; wrote {work}")
    if a.mode in ("all", "draws"):
        out = a.out or sp.RESULTS_ROOT / sp._profile(a.species).slug
        steps = run(work, out, a.season, a.B, a.jobs)
        if a.check and not check(steps, a.species):
            sys.exit(1)


if __name__ == "__main__":
    main()
