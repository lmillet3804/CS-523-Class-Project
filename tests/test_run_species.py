"""Exercise real Dask processes and notebook kernels without the private eBird inputs.

Run: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import nbformat
from distributed import Client, LocalCluster

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from run_species import NOTEBOOKS, run_one


def active_kernel_pids():
    import psutil
    return [p.pid for p in psutil.Process().children(recursive=True)
            if p.is_running() and "ipykernel_launcher" in " ".join(p.cmdline())]


class DistributedSpeciesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.temp.name)
        (cls.base / "ipython").mkdir()
        cls.sources = cls.base / "notebooks"
        cls.sources.mkdir()
        for key, filename in NOTEBOOKS.items():
            code = f'''
import json, os, sys, time
from pathlib import Path
import numpy as np
species = os.environ['SPECIES']
out = Path(os.environ['RESULTS_DIR']) / species
out.mkdir(parents=True, exist_ok=True)
if {key!r} != '02':
    assert (out / '02.json').exists(), 'notebook dependencies did not run first'
if {key!r} == '03' and species == 'dunlin':
    raise RuntimeError('intentional test failure')
started = time.time()
time.sleep(0.5)
record = {{'species': species, 'python': sys.executable,
           'value': float(np.random.default_rng(1).normal()),
           'started': started, 'finished': time.time()}}
(out / '{key}.json').write_text(json.dumps(record))
print(species)
'''
            nb = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(code)])
            # Deliberately unusable metadata: the runner must select its own Python.
            nb.metadata.kernelspec = {"name": "missing-team-kernel", "display_name": "Unavailable", "language": "python"}
            nbformat.write(nb, cls.sources / filename)
        cls.cluster = LocalCluster(n_workers=2, threads_per_worker=1, processes=True,
                                   host="127.0.0.1", dashboard_address=None)
        cls.client = Client(cls.cluster)
        cls.client.wait_for_workers(2)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.cluster.close()
        cls.temp.cleanup()

    def submit(self, slug, which, destination):
        env = {**os.environ, "IPYTHONDIR": str(self.base / "ipython" / slug)}
        return self.client.submit(run_one, slug, which, False, str(destination),
                                  env, str(self.sources), pure=False, retries=0)

    def test_parallel_species_and_reused_workers_match_serial(self):
        parallel = self.base / "parallel"
        species = ["sanderling", "dunlin", "osprey"]
        results = self.client.gather([self.submit(s, ["02", "04"], parallel) for s in species])
        self.assertEqual(len({r["worker_pid"] for r in results}), 2)
        self.assertEqual(len({r["worker"] for r in results}), 2)
        intervals = []
        for slug, result in zip(species, results):
            self.assertEqual([r[3] for r in result["notebooks"]], ["ok", "ok"])
            for key in ["02", "04"]:
                record = json.loads((parallel / slug / f"{key}.json").read_text())
                self.assertEqual(record["species"], slug)
                self.assertEqual(Path(record["python"]).resolve(), Path(sys.executable).resolve())
                nb = nbformat.read(parallel / slug / "notebooks" / NOTEBOOKS[key], 4)
                self.assertEqual(nb.cells[0].execution_count, 1)
                intervals.append((record["started"], record["finished"], result["worker"]))
        self.assertTrue(any(max(a[0], b[0]) < min(a[1], b[1])
                            for a in intervals for b in intervals if a[2] != b[2]),
                        "species computations did not overlap")

        # Pin to one worker, submit one at a time, and compare deterministic outputs.
        serial = self.base / "serial"
        worker = next(iter(self.client.scheduler_info()["workers"]))
        for slug in species:
            result = self.client.submit(run_one, slug, ["02", "04"], False, str(serial),
                                        {**os.environ, "IPYTHONDIR": str(self.base / "ipython" / slug)},
                                        str(self.sources), workers=[worker],
                                        pure=False).result()
            self.assertTrue(all(r[3] == "ok" for r in result["notebooks"]))
            for key in ["02", "04"]:
                a = json.loads((parallel / slug / f"{key}.json").read_text())
                b = json.loads((serial / slug / f"{key}.json").read_text())
                self.assertEqual((a["species"], a["value"]), (b["species"], b["value"]))
        self.assertTrue(all(not pids for pids in self.client.run(active_kernel_pids).values()))

    def test_failure_stops_one_species_and_preserves_notebook(self):
        destination = self.base / "failure"
        failed, good = self.client.gather([
            self.submit("dunlin", ["02", "03", "04", "05"], destination),
            self.submit("osprey", ["02", "03", "04", "05"], destination),
        ])
        self.assertEqual([r[1] for r in failed["notebooks"]], ["02", "03"])
        self.assertIn("intentional test failure", failed["notebooks"][-1][3])
        self.assertFalse((destination / "dunlin" / "04.json").exists())
        nb = nbformat.read(destination / "dunlin" / "notebooks" / NOTEBOOKS["03"], 4)
        self.assertEqual(nb.cells[0].outputs[-1].output_type, "error")
        self.assertEqual([r[3] for r in good["notebooks"]],
                         ["ok", "ok", "ok", "skipped (no northern sites)"])
        self.assertTrue(all(not pids for pids in self.client.run(active_kernel_pids).values()))

    def test_cli_writes_log_orders_dependencies_and_returns_failure(self):
        import duckdb

        database = self.base / "fixture.duckdb"
        with duckdb.connect(str(database)) as con:
            for name in ["checklists", "detections", "records_all"]:
                con.execute(f"CREATE TABLE {name} (fixture INTEGER)")
        destination = self.base / "cli"
        run_log = destination / "run.json"
        # Launch the real script entry point, not an imported main(). Dask must
        # import the task's kernel-manager class rather than pickle __main__.
        source_dir = self.base / "cli-src"
        shutil.copytree(self.sources, source_dir)
        for filename in ["run_species.py", "trend_pipeline.py", "species_profiles.py"]:
            shutil.copy2(ROOT / "src" / filename, source_dir / filename)
        (source_dir / "shoreline_habitat.py").write_text(
            "from pathlib import Path\n"
            "def fetch(site, layer):\n"
            "    with (Path(__file__).parent / 'prefetch.txt').open('a') as f:\n"
            "        f.write(site + '/' + layer + '\\n')\n", encoding="utf-8")
        env = {**os.environ, "TREND_DB": str(database), "DATA_DIR": str(self.base),
               "IPYTHONDIR": str(self.base / "ipython" / "cli")}
        process = subprocess.run([
            sys.executable, str(source_dir / "run_species.py"), "dunlin", "Dunlin", "osprey",
            "--notebooks", "04", "03", "02", "--jobs", "2", "--results-dir", str(destination),
            "--run-log", str(run_log),
        ], env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
        report = json.loads(run_log.read_text())
        self.assertEqual(report["species"], ["dunlin", "osprey"])
        self.assertEqual(report["notebooks"], ["02", "03", "04"])
        self.assertEqual(len(report["workers"]), 2)
        self.assertEqual((source_dir / "prefetch.txt").read_text().splitlines(),
                         ["dauphin/shore", "dauphin/sand"])
        self.assertGreater(report["elapsed_seconds"], 0)
        self.assertEqual(len({r["worker_pid"] for r in report["results"]}), 2)
        self.assertIn("intentional test failure", report["results"][0]["notebooks"][-1][3])
        self.assertEqual(report["results"][1]["notebooks"][-1][3], "ok")


if __name__ == "__main__":
    unittest.main()
