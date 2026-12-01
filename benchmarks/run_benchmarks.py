"""Time every stage of the project, from the raw eBird files to the cross-species summary.

    python benchmarks/run_benchmarks.py                       # every stage, Dask sweep 1 2 4 8 workers
    python benchmarks/run_benchmarks.py --workers 1 4         # a shorter sweep
    python benchmarks/run_benchmarks.py --only dask_8 summary # selected stages (names from --list)
    python benchmarks/run_benchmarks.py --list

Each stage runs as a subprocess from the project root with the project's .env. For each stage the
harness records the wall time, the exit code and the peak memory of the whole process tree (the sum
of resident set sizes, sampled every 0.5 s, so it includes Dask workers and notebook kernels). It
writes everything to benchmarks/results/<host>-<timestamp>.json, along with the machine, Python and
package versions, the git commit and each Dask run's per-notebook timings.

Stages, in dependency order:
    cbc_extract      src/extract_cbc_circle.py on the Audubon CBC download (CBC_RAW_ZIP)
    db_build         notebook 01: Alabama EBD + sampling-event file -> data/dauphin_island.duckdb
    ontario_<site>   ontario_process.build_site(rebuild=True) for each Ontario site and the ISS table
    readiness        species_readiness.ipynb
    dask_<n>         run_species.py --all, notebooks 02-05, n worker processes (one per sweep value);
                     the largest n writes to results/, the others to results/bench-<n>-workers/
    summary          species_summary.ipynb (on the results/ tree)
    spring_naive_<n> spring_naive_intervals.py with n processes (export + 200 draws per step)
    spring_ladder_<n> season_ladder.py --season spring with n processes (60 draws per step)
    tests            python -m unittest discover -s tests

After the sweep, `compare` checks that every CSV the Dask runs wrote is identical across worker
counts (it does not run anything, so it takes no time).

The stages read the raw inputs named in .env (EBD_SRC_DB, EBD_SED_FILE, ON_SRC_DB, ON_SED_FILE,
CBC_RAW_ZIP, CBC_TRENDS_ZIP). Everything they write is checklist-level or aggregate output that
the normal pipeline writes too; the timing JSON itself holds no checklist-level data.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import threading
import time
from importlib import metadata
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PY = sys.executable


def nb(name: str, out_dir: str) -> list[str]:
    """Execute a notebook from src/ (its working directory) and save the run to out_dir."""
    return [PY, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", f"src/{name}",
            "--output-dir", out_dir, "--ExecutePreprocessor.timeout=-1",
            "--ExecutePreprocessor.kernel_name=python3"]


def stages(workers: list[int], spring_jobs: list[int]) -> list[tuple[str, list[str], dict]]:
    """(name, command, extra environment) for every stage, in dependency order."""
    top = max(workers)
    out = [
        ("cbc_extract", [PY, "src/extract_cbc_circle.py"], {}),
        ("db_build", nb("01_build_database.ipynb", "benchmarks/executed"), {}),
    ]
    sys.path.insert(0, str(SRC))
    import ontario_process as on                       # noqa: E402  (site list only)
    for site in (*on.SITES, on.ONTARIO_ISS):
        code = ("import os, sys; sys.path.insert(0, 'src'); import ontario_process as on; "
                f"s = next(x for x in (*on.SITES, on.ONTARIO_ISS) if x.name == {site.name!r}); "
                "print(on.build_site(s, os.environ['ON_SRC_DB'], os.environ['ON_SED_FILE'], rebuild=True))")
        out.append((f"ontario_{site.name}", [PY, "-c", code], {}))
    out.append(("readiness", nb("species_readiness.ipynb", "benchmarks/executed"), {}))
    # Largest worker count first: it writes the results/ tree that the summary reads.
    for n in sorted(workers, reverse=True):
        cmd = [PY, "src/run_species.py", "--all", "--jobs", str(n),
               "--run-log", f"benchmarks/executed/dask_{n}_workers.json"]
        if n != top:
            cmd += ["--results-dir", f"results/bench-{n}-workers"]
        out.append((f"dask_{n}", cmd, {}))
    out.append(("summary", nb("species_summary.ipynb", "benchmarks/executed"), {}))
    for n in spring_jobs:
        out.append((f"spring_naive_{n}", [PY, "src/spring_naive_intervals.py", "--jobs", str(n),
                                         "--out", f"benchmarks/executed/spring_naive_{n}"], {}))
    for n in spring_jobs:
        out.append((f"spring_ladder_{n}", [PY, "src/season_ladder.py", "--season", "spring", "--jobs", str(n),
                                          "--out", f"benchmarks/executed/spring_ladder_{n}"], {}))
    out.append(("tests", [PY, "-m", "unittest", "discover", "-s", "tests"], {}))
    return out


def run_stage(name: str, cmd: list[str], extra_env: dict, log_dir: Path) -> dict:
    """Run one stage; return wall time, exit code and peak process-tree memory."""
    env = {**os.environ, **extra_env}
    log = log_dir / f"{name}.log"
    peak = {"rss": 0, "procs": 0}
    started_at = dt.datetime.now().isoformat(timespec="seconds")
    t0 = time.perf_counter()
    with open(log, "w") as fh:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT)
        root = psutil.Process(proc.pid)
        done = threading.Event()

        def sample():
            while not done.is_set():
                try:
                    tree = [root, *root.children(recursive=True)]
                    rss = 0
                    for p in tree:
                        try:
                            rss += p.memory_info().rss
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass
                    peak["rss"] = max(peak["rss"], rss)
                    peak["procs"] = max(peak["procs"], len(tree))
                except psutil.NoSuchProcess:
                    pass
                done.wait(0.5)

        th = threading.Thread(target=sample, daemon=True)
        th.start()
        code = proc.wait()
        done.set()
        th.join()
    wall = time.perf_counter() - t0
    row = {"stage": name, "command": " ".join(cmd[1:]) if cmd[0] == PY else " ".join(cmd),
           "started_at": started_at, "wall_seconds": round(wall, 2), "exit_code": code,
           "peak_rss_mib": round(peak["rss"] / 2**20, 1), "max_processes": peak["procs"]}
    print(f"{name:24s} exit {code}  {wall:8.1f} s  peak {row['peak_rss_mib']:8.1f} MiB  "
          f"({peak['procs']} processes)", flush=True)
    return row


def machine() -> dict:
    info = {"host": socket.gethostname(), "platform": platform.platform(), "machine": platform.machine(),
            "python": platform.python_version(), "logical_cpus": psutil.cpu_count(),
            "physical_cpus": psutil.cpu_count(logical=False),
            "ram_gib": round(psutil.virtual_memory().total / 2**30, 2)}
    if sys.platform == "darwin":
        for key, name in (("machdep.cpu.brand_string", "cpu"), ("hw.perflevel0.physicalcpu", "performance_cores"),
                          ("hw.perflevel1.physicalcpu", "efficiency_cores")):
            try:
                info[name] = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True).stdout.strip()
            except OSError:
                pass
        try:
            info["power"] = subprocess.run(["pmset", "-g", "batt"], capture_output=True,
                                           text=True).stdout.splitlines()[0].strip()
        except (OSError, IndexError):
            pass
    pkgs = ["duckdb", "pandas", "numpy", "scipy", "statsmodels", "pyarrow", "dask", "distributed",
            "nbclient", "nbconvert", "ipykernel", "psutil"]
    info["packages"] = {}
    for p in pkgs:
        try:
            info["packages"][p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pass
    return info


def compare(workers: list[int]) -> dict:
    """Are the CSVs from every Dask run byte-identical to the run with the most workers?"""
    top = max(workers)
    base = ROOT / "results"
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    report = {"reference": f"{top} workers (results/)", "runs": {}}
    for n in workers:
        if n == top:
            continue
        other = base / f"bench-{n}-workers"
        same, differ, missing = 0, [], []
        # every CSV this run wrote, against the same file from the reference run
        for q in sorted(other.glob("*/stage[2-5]_*.csv")):
            rel = q.relative_to(other)
            if not (base / rel).exists():
                missing.append(str(rel))
            elif sha(q) == sha(base / rel):
                same += 1
            else:
                differ.append(str(rel))
        report["runs"][f"{n} workers"] = {"identical": same, "different": differ, "missing_in_reference": missing}
        print(f"compare {n} vs {top} workers: {same} identical, {len(differ)} different, "
              f"{len(missing)} missing in the reference")
    return report


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return os.getenv("BENCH_COMMIT")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8], help="Dask worker counts to sweep")
    ap.add_argument("--spring-jobs", type=int, nargs="+", default=[1, 8], help="process counts for the spring scripts")
    ap.add_argument("--only", nargs="+", help="run only these stages")
    ap.add_argument("--list", action="store_true", help="list the stages and exit")
    ap.add_argument("--keep-going", action="store_true", help="continue after a failed stage")
    ap.add_argument("--out", type=Path, help="timing JSON (default benchmarks/results/<host>-<timestamp>.json)")
    a = ap.parse_args(argv)

    plan = stages(a.workers, a.spring_jobs)
    if a.list:
        for name, cmd, _ in plan:
            print(f"{name:24s} {' '.join(cmd[1:]) if cmd[0] == PY else ' '.join(cmd)}")
        return 0
    if a.only:
        unknown = set(a.only) - {n for n, *_ in plan}
        if unknown:
            ap.error(f"unknown stage(s): {sorted(unknown)}")
        plan = [s for s in plan if s[0] in a.only]

    stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    out = a.out or ROOT / "benchmarks" / "results" / f"{socket.gethostname().split('.')[0]}-{stamp}.json"
    log_dir = ROOT / "benchmarks" / "executed" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {"started_at": dt.datetime.now().isoformat(timespec="seconds"), "commit": git_commit(),
              "machine": machine(), "workers": a.workers, "spring_jobs": a.spring_jobs, "stages": []}
    t0 = time.perf_counter()
    failed = False
    for name, cmd, extra in plan:
        row = run_stage(name, cmd, extra, log_dir)
        if name.startswith("dask_"):
            n = name.split("_")[1]
            run_log = ROOT / "benchmarks" / "executed" / f"dask_{n}_workers.json"
            if run_log.exists():
                r = json.loads(run_log.read_text())
                row["dask"] = {"elapsed_seconds": r.get("elapsed_seconds"), "workers": len(r.get("workers", [])),
                               "notebooks": [{"species": s, "notebook": k, "seconds": round(t, 2), "status": st}
                                             for res in r.get("results", []) for s, k, t, st in res["notebooks"]]}
        report["stages"].append(row)
        out.write_text(json.dumps(report, indent=2))          # keep partial results if a later stage dies
        if row["exit_code"] != 0:
            failed = True
            if not a.keep_going:
                break
    dask_runs = [w for w in a.workers if any(s["stage"] == f"dask_{w}" for s in report["stages"])]
    if len(dask_runs) > 1:
        report["output_comparison"] = compare(dask_runs)
    report["total_wall_seconds"] = round(time.perf_counter() - t0, 1)
    out.write_text(json.dumps(report, indent=2))
    print(f"wrote {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
