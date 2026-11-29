"""Run notebooks 02-05 for one or more species profiles (species_profiles.py), end to end.

    python src/run_species.py sanderling                 # one species
    python src/run_species.py --all --jobs 4             # local Dask cluster, 4 species at a time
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
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from uuid import uuid4

from jupyter_client import AsyncKernelManager

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

NOTEBOOKS = {"02": "02_trend_pipeline.ipynb", "03": "03_bias_adjustment_steps.ipynb",
             "04": "04_validation.ipynb", "05": "05_northern_comparison.ipynb"}


class EnvironmentKernelManager(AsyncKernelManager):
    """Use the runner's Python while leaving kernel ownership/cleanup to nbclient."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.kernel_spec.argv = [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"]


def run_one(slug: str, which: list[str], in_place: bool, results_root: str,
            kernel_env: dict[str, str], notebook_dir: str = str(HERE)) -> dict:
    """One Dask task per species; notebooks run in order in fresh Python kernels."""
    import nbformat
    from distributed import get_worker
    from nbclient import NotebookClient
    from species_profiles import get_profile

    p = get_profile(slug)
    source_dir = Path(notebook_dir)
    out_dir = source_dir if in_place else Path(results_root) / p.slug / "notebooks"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Set the kernel environment explicitly: workers are reused for later species.
    env = {**kernel_env, "SPECIES": slug, "RESULTS_DIR": results_root}
    started = time.perf_counter()
    log = []
    for key in which:
        if key == "05" and not p.northern_sites:
            log.append((slug, key, 0.0, "skipped (no northern sites)"))
            continue
        nb = None
        t = time.perf_counter()
        try:
            nb = nbformat.read(source_dir / NOTEBOOKS[key], 4)
            # Notebook metadata may refer to a different machine's kernel. Always
            # use the environment that launched this runner, including on Windows.
            NotebookClient(nb, kernel_name="python3", kernel_manager_class=EnvironmentKernelManager,
                           timeout=None, resources={"metadata": {"path": str(source_dir)}}).execute(env=env)
            status = "ok"
        except Exception as e:                      # keep the partly-run notebook, with its traceback
            status = f"FAILED: {type(e).__name__}: {str(e).strip().splitlines()[-1][:200] if str(e).strip() else ''}"
        if nb is not None:
            try:
                nbformat.write(nb, out_dir / NOTEBOOKS[key])
            except Exception as e:
                status = f"FAILED: saving notebook: {type(e).__name__}: {e}"
        elapsed = time.perf_counter() - t
        log.append((slug, key, elapsed, status))
        print(f"{slug:24s} {key}  {elapsed:6.1f} s  {status}", flush=True)
        if status != "ok":
            break
    return {"species": slug, "worker": get_worker().address, "worker_pid": os.getpid(),
            "elapsed_seconds": time.perf_counter() - started, "notebooks": log}


def main(argv=None) -> int:
    from species_profiles import PROFILES, get_profile

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("species", nargs="*", help="profile slugs or common names")
    ap.add_argument("--all", action="store_true", help="every approved profile")
    ap.add_argument("--notebooks", nargs="+", default=list(NOTEBOOKS), choices=list(NOTEBOOKS))
    ap.add_argument("--in-place", action="store_true", help="save the executed notebooks over the ones in src/")
    ap.add_argument("--jobs", type=int, default=1, help="species run at the same time")
    ap.add_argument("--results-dir", type=Path, help="separate output root, e.g. results/benchmark-2-workers")
    ap.add_argument("--run-log", type=Path, help="JSON timing/status log (default: RESULTS_DIR/dask_runs/<run>.json)")
    a = ap.parse_args(argv)
    if a.jobs < 1:
        ap.error("--jobs must be at least 1")
    try:
        slugs = list(PROFILES) if a.all else list(dict.fromkeys(get_profile(s).slug for s in a.species))
    except (KeyError, ValueError) as e:
        ap.error(str(e))
    if not slugs:
        ap.error("name a species or use --all")
    if a.in_place and len(slugs) > 1:
        ap.error("--in-place takes one species")

    import trend_pipeline as sp                      # loads the project's .env
    if not sp.DB.is_file():
        ap.error(f"species database not found: {sp.DB}. Run src/01_build_database.ipynb first "
                 "with EBD_SRC_DB and EBD_SED_FILE set in .env, or set TREND_DB to an existing species database.")
    import duckdb
    try:
        with duckdb.connect(str(sp.DB), read_only=True) as con:
            tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        needed = {"checklists", "detections"} | ({"records_all"} if "03" in a.notebooks else set())
        if missing := needed - tables:
            ap.error(f"{sp.DB} is missing tables {sorted(missing)}; rebuild with src/01_build_database.ipynb")
    except duckdb.Error as e:
        ap.error(f"cannot open species database {sp.DB}: {e}")

    try:
        from distributed import Client, LocalCluster
    except ImportError:
        ap.error('Dask is missing; install with python -m pip install "dask[distributed]"')
    # Import by module name when launched as a script. Serializing __main__'s
    # traitlets-based kernel manager by value breaks its class-valued traits.
    from run_species import run_one as species_task

    results_root = (a.results_dir or sp.RESULTS_ROOT).resolve()
    # Resolve relative input paths before notebooks change their working directory to src/.
    env = os.environ.copy()
    for key in ("EBD_SRC_DB", "EBD_SED_FILE", "CBC_RAW_ZIP", "CBC_TRENDS_ZIP", "ON_SRC_DB", "ON_SED_FILE",
                "CBC_DATES_CSV", "REFERENCE_DIR"):
        if env.get(key):
            env[key] = str(sp._path(key, env[key]).resolve())
    env.update(DATA_DIR=str(sp.DATA_DIR.resolve()), TREND_DB=str(sp.DB.resolve()), RESULTS_DIR=str(results_root))
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        env.setdefault(key, "1")                    # avoid nested BLAS parallelism in every kernel
    # Canonical dependency order, even if --notebooks was supplied out of order.
    which = [key for key in NOTEBOOKS if key in a.notebooks]
    shoreline_sites = set()
    for slug in slugs:
        profile = get_profile(slug)
        if profile.habitat == "beach":
            if "03" in which:
                shoreline_sites.add("dauphin")
            if "05" in which and profile.northern_sites:
                shoreline_sites.update(("dauphin", *profile.northern_sites))
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    run_log = a.run_log or results_root / "dask_runs" / f"{run_id}.json"
    report = {"run_id": run_id, "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "python": sys.executable, "requested_workers": a.jobs, "species": slugs,
              "notebooks": which, "results_dir": str(results_root),
              "draw_settings": {k: env[k] for k in ("TREND_B", "TREND_B_STEP", "TREND_B_SENS", "TREND_B_REF", "TREND_REPS") if k in env}}
    started = time.perf_counter()
    results = []
    try:
        # All beach species share these files. Fetch once before parallel tasks:
        # simultaneous requests cause Overpass rate limits and race on the cache.
        if shoreline_sites:
            from shoreline_habitat import fetch
            for site in sorted(shoreline_sites):
                for layer in ("shore", "sand"):
                    print(f"Preparing shared map: {site}/{layer}", flush=True)
                    fetch(site, layer)
        # One species per worker process. Multiple threads would share environment
        # and module state; model fits are already repeated inside each notebook.
        with LocalCluster(n_workers=a.jobs, threads_per_worker=1, processes=True,
                          host="127.0.0.1", dashboard_address=None) as cluster:
            with Client(cluster) as client:
                client.wait_for_workers(a.jobs)
                report["workers"] = list(client.scheduler_info()["workers"])
                print(f"Dask: {len(report['workers'])} worker process(es), 1 thread each", flush=True)
                futures = [client.submit(species_task, slug, which, a.in_place, str(results_root), env,
                                         pure=False, retries=0) for slug in slugs]
                # Retain independent successes even if another species' task crashes.
                for slug, future in zip(slugs, futures):
                    try:
                        results.append(future.result())
                    except Exception as e:
                        results.append({"species": slug, "notebooks": [(slug, "task", 0.0,
                                        f"FAILED: {type(e).__name__}: {e}")]})
    except Exception as e:
        report["cluster_error"] = f"{type(e).__name__}: {e}"
        print(f"Dask cluster failed: {report['cluster_error']}", file=sys.stderr)
    finally:
        report.update(elapsed_seconds=time.perf_counter() - started, results=results)
        run_log.parent.mkdir(parents=True, exist_ok=True)
        run_log.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Run log: {run_log.resolve()}", flush=True)
    logs = [row for result in results for row in result["notebooks"]]
    failed = [r for r in logs if r[3].startswith("FAILED")]
    skipped = sum(r[3].startswith("skipped") for r in logs)
    print(f"\n{len(logs)} notebook/task records, {skipped} skipped, {len(failed)} failed; "
          f"{report['elapsed_seconds']:.1f} s total")
    for r in failed:
        print("  ", *r)
    return 1 if failed or "cluster_error" in report else 0


if __name__ == "__main__":
    sys.exit(main())
