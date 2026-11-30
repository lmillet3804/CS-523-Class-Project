"""Naive trends for one season with observer-bootstrap intervals (notebook 03's N0 and N1 steps).

Notebook 03 runs the naive steps for the profile's season only (winter for Sanderling). This
script runs the same two steps for another season, by default spring, so the slide-6
"naive trap" figure can be drawn for spring as well:

    N0  total birds reported per season, from every approved record (any protocol)
    N1  mean count per complete checklist, all habitats, no effort caps (absences = 0,
        'X' counts dropped)

Both use the pipeline's own functions (`resample_observers`, `simple_index`,
`trend_from_index`, `summarize`) and the same seeds as `run_draws`: draw 0 is the
full data, draw b uses `default_rng([seed, b])`. So the results are identical whether the
draws run serially or across processes.

The work runs in two parts, so the draws can run on a machine without the database:

    # everything locally (needs data/dauphin_island.duckdb)
    python src/spring_naive_intervals.py --jobs 8

    # or: export the inputs, run the draws elsewhere, write results back here
    python src/spring_naive_intervals.py export --inputs /tmp/spring_inputs
    python src/spring_naive_intervals.py draws --inputs /tmp/spring_inputs --jobs 8 --out /tmp/spring_out
    # then copy /tmp/spring_out/*.csv|json into results/<species>/

Writes results/<species>/stage3_<season>_naive_summary.csv, ..._annual_index.csv, ..._meta.json.
The exported inputs are checklist-level (checklist and observer ids): keep them out of git.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trend_pipeline as sp  # noqa: E402

COLS = ["checklist_id", "observer_id", "season_year", "count"]
STEPS = {  # step code -> (label, input file, simple_index kind)
    "N0": ("all records, total count", "records.csv.gz", "sum"),
    "N1": ("mean per complete checklist", "checklists.csv.gz", "mean"),
}


def export(species: str, season: str, first: int, last: int, inputs: Path) -> None:
    """Write the two checklist-level inputs (records for N0, zero-filled checklists for N1)."""
    inputs.mkdir(parents=True, exist_ok=True)
    years = lambda d: d[d["season_year"].between(first, last)]
    records = sp.load_records(species)
    records = years(records[records["season"] == season])
    loose = sp.Filters(season=season, habitat=None, max_duration=None, max_distance=None, max_observers=None,
                       protocols=None, exclude_structured=False, exclude_cbc_day=False)
    checklists = years(sp.apply_filters(sp.load_species(species), loose))
    records[COLS].to_csv(inputs / "records.csv.gz", index=False)
    checklists[COLS].to_csv(inputs / "checklists.csv.gz", index=False)
    print(f"exported {len(records):,} records and {len(checklists):,} checklists to {inputs}")


# Worker state: each process loads the inputs once
_DATA: dict[str, pd.DataFrame] = {}


def _load(inputs: str) -> None:
    for code, (_, fname, _) in STEPS.items():
        df = pd.read_csv(Path(inputs) / fname)
        # same fixed order as run_draws, so a seed picks the same rows on every machine
        _DATA[code] = df.sort_values("checklist_id", kind="stable").reset_index(drop=True)


def _draw(task: tuple[str, int, int]):
    """One draw of one step, exactly as `sp.run_draws(df, kind=...)` does it."""
    code, b, seed = task
    df, kind = _DATA[code], STEPS[code][2]
    rng = np.random.default_rng([seed, b])
    idx = sp.simple_index(df if b == 0 else sp.resample_observers(df, rng), kind)
    if idx is None or (idx["index"] <= 0).any():
        return code, b, None
    return code, b, idx.assign(draw=b)


def draws(inputs: Path, out: Path, season: str, B: int, seed: int, jobs: int) -> None:
    t0 = time.perf_counter()
    tasks = [(code, b, seed) for code in STEPS for b in range(B + 1)]
    if jobs > 1:
        with ProcessPoolExecutor(jobs, initializer=_load, initargs=(str(inputs),)) as ex:
            results = list(ex.map(_draw, tasks, chunksize=max(1, len(tasks) // (jobs * 8))))
    else:
        _load(str(inputs))
        results = [_draw(t) for t in tasks]
    elapsed = time.perf_counter() - t0

    _load(str(inputs))
    summ_rows, ann_rows = [], []
    for code, (label, _, kind) in STEPS.items():
        idx = [r for c, _, r in results if c == code and r is not None]
        failed = sum(1 for c, b, r in results if c == code and b > 0 and r is None)
        index_draws = pd.concat(idx, ignore_index=True)
        trend_draws = pd.DataFrame({"draw": [d["draw"].iloc[0] for d in idx],
                                    "pct_per_year": [100 * sp.trend_from_index(d) for d in idx]})
        ann, s = sp.summarize(index_draws, trend_draws)
        df = _DATA[code]
        counts = df.groupby("season_year").agg(n_checklists=("checklist_id", "nunique"),
                                               n_observers=("observer_id", "nunique")).reset_index()
        ann_rows.append(ann.merge(counts, on="season_year", how="left").assign(step=code))
        summ_rows.append({"step": code, "label": label, "rows": len(df), **s, "failed_draws": failed})

    out.mkdir(parents=True, exist_ok=True)
    stem = f"stage3_{season}_naive"
    pd.DataFrame(summ_rows).to_csv(out / f"{stem}_summary.csv", index=False)
    pd.concat(ann_rows, ignore_index=True).to_csv(out / f"{stem}_annual_index.csv", index=False)
    meta = {"season": season, "B": B, "seed": seed, "jobs": jobs, "draw_seconds": round(elapsed, 2),
            "years": sorted(int(y) for y in _DATA["N1"]["season_year"].unique()),
            "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (out / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2))
    print(pd.DataFrame(summ_rows).round(2).to_string(index=False))
    print(f"{len(tasks)} draws on {jobs} process(es) in {elapsed:.1f} s; wrote {stem}_* to {out}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", nargs="?", default="all", choices=["all", "export", "draws"])
    ap.add_argument("--species", default="sanderling")
    ap.add_argument("--season", default="spring", choices=list(sp.SEASON_MONTHS))
    ap.add_argument("--first", type=int, default=2012, help="first season year (default 2012, as on the winter slide)")
    ap.add_argument("--last", type=int, default=2026)
    ap.add_argument("--B", type=int, default=200, help="bootstrap draws per step (pipeline default 200)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=1, help="worker processes for the draws")
    ap.add_argument("--inputs", type=Path, help="folder for the exported inputs")
    ap.add_argument("--out", type=Path, help="results folder (default results/<species>/)")
    a = ap.parse_args(argv)

    if a.mode in ("all", "export"):
        a.inputs = a.inputs or sp.DATA_DIR / f"{a.season}_naive_inputs"
        export(a.species, a.season, a.first, a.last, a.inputs)
    if a.mode in ("all", "draws"):
        if a.inputs is None:
            ap.error("draws needs --inputs")
        out = a.out or sp.RESULTS_ROOT / sp._profile(a.species).slug
        draws(a.inputs, out, a.season, a.B, a.seed, a.jobs)


if __name__ == "__main__":
    main()
