"""Run notebooks 02-05 for one or more species profiles (species_profiles.py), end to end.

    python src/run_species.py sanderling                 # one species
    python src/run_species.py --all --jobs 4             # every approved profile, 4 species at a time
    python src/run_species.py dunlin --notebooks 02 03   # only some notebooks
    python src/run_species.py sanderling --in-place      # overwrite the notebooks in src/ with this run

Each executed notebook is saved to results/<species>/notebooks/ (unless --in-place), so the copies in src/
keep showing the default species. Notebook 05 is skipped for profiles without northern_sites. Notebook 01 is
not run here: it builds the database once for every candidate species.

Draw counts can be lowered for a quick test with TREND_B, TREND_B_STEP, TREND_B_SENS, TREND_B_REF, TREND_REPS.
Exits with status 1 if any notebook failed; the failed notebook is saved with its error.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

NOTEBOOKS = {"02": "02_trend_pipeline.ipynb", "03": "03_bias_adjustment_steps.ipynb",
             "04": "04_validation.ipynb", "05": "05_northern_comparison.ipynb"}


def run_one(slug: str, which: list[str], in_place: bool) -> list[tuple[str, str, float, str]]:
    """Execute the notebooks for one species in order; stop at the first failure (later ones need its output)."""
    import nbformat
    from nbclient import NotebookClient

    import trend_pipeline as sp
    from species_profiles import get_profile

    os.environ["SPECIES"] = slug                     # read by the notebooks' first cell (this process only)
    p = get_profile(slug)
    out_dir = HERE if in_place else sp.RESULTS_ROOT / p.slug / "notebooks"
    out_dir.mkdir(parents=True, exist_ok=True)
    log = []
    for key in which:
        if key == "05" and not p.northern_sites:
            log.append((slug, key, 0.0, "skipped (no northern sites)"))
            continue
        nb = nbformat.read(HERE / NOTEBOOKS[key], 4)
        t = time.time()
        try:
            NotebookClient(nb, timeout=None, resources={"metadata": {"path": str(HERE)}}).execute()
            status = "ok"
        except Exception as e:                      # keep the partly-run notebook, with its traceback
            status = f"FAILED: {type(e).__name__}: {str(e).strip().splitlines()[-1][:200] if str(e).strip() else ''}"
        nbformat.write(nb, out_dir / NOTEBOOKS[key])
        log.append((slug, key, time.time() - t, status))
        print(f"{slug:24s} {key}  {time.time() - t:6.0f} s  {status}", flush=True)
        if status != "ok":
            break
    return log


def main(argv=None) -> int:
    from species_profiles import PROFILES, get_profile

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("species", nargs="*", help="profile slugs or common names")
    ap.add_argument("--all", action="store_true", help="every approved profile")
    ap.add_argument("--notebooks", nargs="+", default=list(NOTEBOOKS), choices=list(NOTEBOOKS))
    ap.add_argument("--in-place", action="store_true", help="save the executed notebooks over the ones in src/")
    ap.add_argument("--jobs", type=int, default=1, help="species run at the same time")
    a = ap.parse_args(argv)
    slugs = list(PROFILES) if a.all else [get_profile(s).slug for s in a.species]
    if not slugs:
        ap.error("name a species or use --all")
    if a.in_place and len(slugs) > 1:
        ap.error("--in-place takes one species")

    with ProcessPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        logs = [r for res in pool.map(run_one, slugs, [a.notebooks] * len(slugs), [a.in_place] * len(slugs)) for r in res]
    failed = [r for r in logs if r[3].startswith("FAILED")]
    print(f"\n{len(logs)} notebooks, {len(failed)} failed")
    for r in failed:
        print("  ", *r)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
