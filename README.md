# CS-523-Class-Project

Trend analysis of spring migrants on Dauphin Island, AL from eBird data.

- `dauphin_dataset.ipynb` – filters the eBird Basic Dataset (DuckDB) to Dauphin Island and writes zero-filled parquet files.
- `analysis.ipynb` – runs the trend/effort analysis on those files.

## Setup

Requires Python 3.11+. Run these commands from the project folder:

```bash
python3 -m venv .venv                # create an isolated environment
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt      # install the pinned package versions
cp .env.example .env                 # Windows: copy .env.example .env
jupyter lab                          # open the notebooks
```

Then edit `.env` to point at the data files on your machine.

## Configuring dataset paths

Machine-specific paths live in `.env`, which is git-ignored and loaded by both notebooks
via `python-dotenv`. `.env.example` lists every variable (e.g. `EBD_SRC_DB` for the source
DuckDB file, `DATA_DIR` for the parquet output/input, `RESULTS_DIR`). Unset variables fall
back to the defaults in the notebooks' config cells, so keep a different `.env` per machine.
Run `dauphin_dataset.ipynb` first, then `analysis.ipynb`.

## Species trend pipeline (`src/`)

Winter relative-abundance trends on Dauphin Island for 14 species, following the design doc (built on Sanderling, *Calidris alba*, which stays the default). One shared engine (`src/trend_pipeline.py`) runs any species from a short profile in `src/species_profiles.py`. Running a new species means adding a profile, not new code. Why these species were chosen: `docs/species_selection.md`; why each setting: `src/species_decisions.md`.

Run `python src/extract_cbc_circle.py <Audubon CBC data request zip>` first (or set `CBC_RAW_ZIP`). It checks the Dauphin Island Christmas Bird Count records (circle ALDI) and writes `data/cbc_dauphin_island_species.csv` (every candidate species) and `data/cbc_dates.csv`.

| Notebook | Does | Writes |
|---|---|---|
| `01_build_database.ipynb` | Filters the eBird data once for every candidate species (complete, Stationary/Traveling, one copy per shared group, habitat zones, NOAA tide, observer skill): a `checklists` table and a long `detections` table | `data/dauphin_island.duckdb` |
| `species_readiness.ipynb` | Checklists, detections and usable years per species, season and habitat, flagged against the sample-size limits | `results/summary/readiness_*.csv` |
| `02_trend_pipeline.ipynb` | Stratified subsampling, repeated B times, with a hurdle model on each draw; annual index and % per year | `results/<species>/stage2_*.csv` |
| `03_bias_adjustment_steps.ipynb` | Naive analysis first, then one bias correction at a time (with paired intervals on each change), a drop-one/add-one covariate table and a sensitivity table | `results/<species>/stage3_*.csv` |
| `04_validation.ipynb` | Compares against the structured surveys (ACBS, ISS), the Dauphin Island CBC, the CBC Trend Viewer and published trends | `results/<species>/stage4_*.csv` |
| `05_northern_comparison.ipynb` | Same pipeline at three Ontario sites (code in `src/ontario_process/`), a pooled Ontario ISS reference for shorebirds, and a sample-size experiment. Only species with `northern_sites`. Needs `ON_SRC_DB`, `ON_SED_FILE` to build the sites | `data/northern/`, `results/<species>/stage5_*.csv` |
| `species_summary.ipynb` | Cross-species table, forest plot, and how many results to expect by chance | `results/summary/species_trends.csv`, `species_forest_plot.png` |
| `beach_method/` | Not part of the pipeline: documents how the beach definition was chosen (keyword main, 200 m shoreline as the second method). See `src/beach_method/README.md` | `results/sanderling/beach_method/` |

Notebooks 02-05 read the species from `SPECIES` (default `sanderling`). To run them for one or every species:

```bash
python src/run_species.py dunlin                 # executed copies go to results/dunlin/notebooks/
python src/run_species.py --all --jobs 4         # every approved profile
python src/run_species.py sanderling --in-place  # refresh the notebooks in src/ (they show Sanderling)
```

The runner uses a local Dask distributed cluster: `--jobs` sets the number of worker
processes, with one thread per worker. One task runs notebooks 02-05 in order for a
species; different species run concurrently. Each notebook uses the Python environment
that launched the runner. Duplicate species are run once, and notebooks are always run
in dependency order. A failing notebook stops that species; other species continue.
The runner exits with status 1 if a notebook or Dask task fails.
Shared shoreline maps are cached before workers start, so species do not download
the same files concurrently. The first beach-sensitivity run needs internet access.

The newer species pipeline needs `data/dauphin_island.duckdb`, built by notebook 01
using both `EBD_SRC_DB` and the eBird sampling-event file (`EBD_SED_FILE`). The older
`dauphin.duckdb` and `data/zerofilled.parquet` do not replace that database. Once built,
notebooks 02-04 need only the species database and any optional validation references.
Notebook 05 additionally needs the Ontario inputs or previously built northern databases.

For an isolated run (including its CSVs and executed notebooks), use:

```bash
python src/run_species.py sanderling dunlin --notebooks 02 03 04 --jobs 2 --results-dir results/dask-check
```

JSON run logs go to `<results-dir>/dask_runs/` by default (`--run-log` overrides the
filename). They record total wall time including cluster startup/shutdown, worker
addresses, worker process IDs, species and notebook timings, Python executable, explicit
draw-count overrides, and failures. The scheduler dashboard is disabled, so Bokeh is
not required. All workers run on the local computer; this does not require cloud access.

To measure scaling, run the same species and draw settings with `--jobs 1`, `2`, and
`4`, using separate result directories. Compare `elapsed_seconds` in the logs and the
numeric CSV results; speedup is the one-worker time divided by each parallel time.
Keep the input data, package versions and random seeds fixed. Memory measurements
must include notebook kernel subprocesses; worker memory alone omits those fits.
The computational reason for Dask here is parallel independent model-fitting workloads,
not the size of the filtered per-species tables. No change is made to the statistical
model, bootstrap seeds or raw-data preprocessing.

Run `python -m unittest discover -s tests -v` to check Dask scheduling with actual
worker processes and notebook kernels. These tests use small controlled notebooks
to verify concurrent species isolation, deterministic serial/parallel results,
dependency order, failure handling, logs and kernel cleanup. They do not require
private eBird inputs and do not validate the scientific results of a full data run.

Local verification on 29 November 2026 is recorded in
`benchmarks/dask_species_verification.json`. After the initial reduced-draw checks,
the full-scale run completed all 42 notebooks (02-04 for all 14 species) successfully
on four Dask worker processes in **1,790.25 s (29 min 50 s)**. It used the default
draw counts: 200 for main trends, 60 per bias-adjustment step, 40 per sensitivity or
covariate comparison, and 200 for applicable survey-reference estimates. All saved
notebooks were fully executed with no error outputs, and all 14 main trends retained
200 valid bootstrap draws. The cormorant M5 step retained 59/60 draws and its `cap k = 1`
sensitivity retained 39/40; these unsuccessful resamples are recorded in the report.

A separate notebook-02 comparison for Sanderling and Dunlin used 200 bootstrap draws
each: one Dask worker took 113.86 s, two took 60.93 s (1.87x), with exact agreement
across all 10 numerical CSV outputs. The corresponding full-scale-run CSVs also match
exactly. The full 14-species run has no serial timing baseline; the 1.87x speedup
applies only to that two-species comparison. CBC inputs and Ontario notebook 05 were
not verified locally. Detailed generated outputs remain in the ignored
`results/dask_verification/` and `results/local_run/` directories.

Reproduce the full-scale run with the project Python environment:

```bash
python src/run_species.py --all --notebooks 02 03 04 --jobs 4 --results-dir results/local_run
```

`TREND_B`, `TREND_B_STEP`, `TREND_B_SENS`, `TREND_B_REF` and `TREND_REPS` lower the draw counts for a quick test. Notebook 01 needs `EBD_SRC_DB` and `EBD_SED_FILE` in `.env` (see `.env.example`); close anything else holding the source `.duckdb` before running it. `sanderling_pipeline.py` is the old name of the engine and still imports.

After notebook 01, check `data/locality_habitat_review.csv`. Habitat classes come from locality names; fix any that look wrong in `data/locality_habitat_overrides.csv` (columns `locality_id, habitat_class, zone`), then re-run notebook 01.

Notebook 04 uses the circle counts above, the Audubon CBC Trend Viewer download (`CBC_TRENDS_ZIP`) and `src/reference/published_trends.csv` (cited trends from Smith et al. 2023, NatureCounts and the Breeding Bird Survey). Missing sources are skipped.

### Study area polygons

All are in `src/reference/` (WGS 84, longitude then latitude). None is an official or surveyed boundary, and the notebooks do not use them yet; notebook 1 still filters by a latitude/longitude box.

| File | Covers | How it was made |
|---|---|---|
| `study_area_all_checklists.geojson` | Every checklist location in the box, including ferry, open-water and bridge-road points | Started from the generated island outline, then hand-edited in geojson.io |
| `study_area_island_only.geojson` | Island locations; most water and bridge-road points left out | Generated from checklist coordinates (concave hull with a small buffer); water points identified by locality name |
| `dauphin_polygon.geojson` | Earlier, tighter hand-drawn outline, used by `src/plot_polygon_outliers.py` | Drawn and hand-edited by the project team in geojson.io; two southeast corners later moved by script to take in nearby points |

> Mapbox. *geojson.io* [web application]. Originally created by Tom MacWright. https://geojson.io (source: https://github.com/mapbox/geojson.io). Accessed November 27, 2026.
