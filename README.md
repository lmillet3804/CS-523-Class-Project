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

## Sanderling trend pipeline (`src/`)

Winter relative-abundance trend for Sanderling (*Calidris alba*) on Dauphin Island, following the design doc. Run the notebooks in order; each reads what the previous one wrote.

Run `python src/extract_cbc_circle.py <Audubon CBC data request zip>` first (or set `CBC_RAW_ZIP`). It checks the Dauphin Island Christmas Bird Count records (circle ALDI) and writes `data/cbc_dauphin_island.csv` and `data/cbc_dates.csv`.

| Notebook | Does | Writes |
|---|---|---|
| `01_build_sanderling_db.ipynb` | Filters and zero-fills the eBird data (complete, Stationary/Traveling, one copy per shared group, habitat zones, NOAA tide, observer skill) | `data/sanderling.duckdb` |
| `02_trend_pipeline.ipynb` | Stratified subsampling, repeated B times, with a hurdle model on each draw; annual index and % per year | `results/sanderling/stage2_*.csv` |
| `03_bias_adjustment_steps.ipynb` | Naive analysis first, then one bias correction at a time, plus a sensitivity table | `results/sanderling/stage3_*.csv` |
| `04_validation.ipynb` | Compares against Audubon Coastal Bird Survey data, the Dauphin Island CBC and published trends | `results/sanderling/stage4_*.csv` |
| `05_northern_comparison.ipynb` | Same pipeline on three Ontario beaches (code in `src/ontario_process/`) and a sample-size experiment. Needs `ON_SRC_DB`, `ON_SED_FILE` | `data/northern/`, `results/sanderling/stage5_*.csv` |
| `beach_method/` | Not part of the pipeline: documents how the beach definition was chosen (keyword main, 200 m shoreline as the second method). See `src/beach_method/README.md` | `results/sanderling/beach_method/` |

Shared code is in `src/sanderling_pipeline.py`. Needs `EBD_SRC_DB` and `EBD_SED_FILE` in `.env` (see `.env.example`). Close anything else holding the source `.duckdb` before running notebook 1.

After notebook 1, check `data/locality_habitat_review.csv`. Habitat classes come from locality names; fix any that look wrong and save the copy as `data/locality_habitat_overrides.csv`, then re-run notebook 1.

Notebook 4 uses the circle counts above, the Audubon CBC Trend Viewer download (`CBC_TRENDS_ZIP`) and, optionally, `src/reference/published_trends.csv`. Missing sources are skipped.

### Study area polygons

All are in `src/reference/` (WGS 84, longitude then latitude). None is an official or surveyed boundary, and the notebooks do not use them yet; notebook 1 still filters by a latitude/longitude box.

| File | Covers | How it was made |
|---|---|---|
| `study_area_all_checklists.geojson` | Every checklist location in the box, including ferry, open-water and bridge-road points | Started from the generated island outline, then hand-edited in geojson.io |
| `study_area_island_only.geojson` | Island locations; most water and bridge-road points left out | Generated from checklist coordinates (concave hull with a small buffer); water points identified by locality name |
| `dauphin_polygon.geojson` | Earlier, tighter hand-drawn outline, used by `src/plot_polygon_outliers.py` | Drawn and hand-edited by the project team in geojson.io; two southeast corners later moved by script to take in nearby points |

> Mapbox. *geojson.io* [web application]. Originally created by Tom MacWright. https://geojson.io (source: https://github.com/mapbox/geojson.io). Accessed November 27, 2026.
