# How the beach method was chosen

This folder documents how we decided which eBird locations count as **beach**. The main pipeline (notebooks 01–05) does not depend on anything here. Outputs go to `results/sanderling/beach_method/`.

## Why it matters

The trend is fitted on beach checklists only, because a checklist from the woods without a Sanderling says nothing about Sanderlings. eBird does not record habitat, so we have to decide it.

**Definition used throughout:** a checklist is beach if the birder was in a position to see open sand or shell beach at the water's edge. This describes what the birder could see, not exactly where the pin is.

## Decision

| Site | Main method | Second method | Where it is used |
|---|---|---|---|
| Dauphin Island | **keyword** (location name; notebook 01) | **shore 200 m** (pin within 200 m of the OpenStreetMap shoreline; `src/shoreline_habitat.py`) | Headline: notebook 02. Second method: sensitivity row in notebook 03 |
| Ontario sites (and Dauphin Island in the north-south comparison) | **shore 200 m** | **keyword** | Notebook 05. The same map rule at every site, so north and south are compared like for like; keyword gives Rondeau only 4 usable years |

## Methods tried (Dauphin Island winter, % change per year, 95% interval)

| Rule | Trend | Why kept or dropped |
|---|---|---|
| keyword | −7.9 (−9.9, −3.4) | **Kept (main).** Matches the busy beach hotspots well. Weakness: the words were chosen after reading location names ranked by Sanderling checklists, so not blind |
| shore 200 m | −5.5 (−7.9, −2.4) | **Kept (second).** Outcome-blind and the same rule works at any site. Weakness: on this narrow island it includes woods (Shell Mound Park, the Airport), which dilutes the trend |
| shore 100 m / 400 m | −7.8 / −5.2 | Dropped: the same rule at other distances; 400 m takes in nearly the whole east end |
| sand 200 m (mapped beach areas) | −10.1 (−13.1, −5.1) | Dropped: loses 4 early winters; OpenStreetMap sand is missing at the northern sites |
| all three rules agree | −9.7 (−16.3, −2.5) | Dropped: only 9 winters |
| no beach filter (habitat zone as covariate) | −6.1 (−7.7, −2.4) | Dropped as a method; it shows the zone term already does part of the work |
| shore 200 m minus hand-drawn woods polygon | −6.6 (−8.8, −2.7) | Not adopted; the polygon also removes the island-wide hotspot |

Every rule shows a decline with its interval below zero. The size depends on the rule. The rules that take in woodland give smaller declines.

## Main findings from this work

- **The decline is mainly in flock size.** The chance of seeing any Sanderling on a standard checklist stays about 0.6–0.8; the number seen falls from about 30–45 (2012–13) to about 10 (2024–26).
- **The decline is steepest in the early, thinly sampled winters:** about −14% per year over 2012–2019 and −6% over 2016–2026 (keyword rule). Leaving out any single winter gives −6.4% to −8.0%.
- **About 93% of winter keyword-beach checklists come from 14 hotspots.** Their pins often sit in parking lots, so labelling those hotspots by hand would matter more than any distance rule.
- **The model's seed noise is about ±0.3 points at Dauphin Island,** so smaller differences between rules are not meaningful. Results used to depend on the order rows came back from the database; that is fixed in `sanderling_pipeline.run_draws`.

## Files

| File | What it does |
|---|---|
| `beach_rules_comparison.ipynb` | Main walk-through: labels under each rule, the busiest locations, drift over time, trends, explanations, and hand-label scoring (Dauphin and Ontario) |
| `habitat_review.py` | Helpers for the notebook (rule definitions, tables, hand-label scoring) |
| `habitat_report_data.py`, `make_habitat_report.py` | Fits and draws `habitat_rules_report.pdf` (yearly indices, flock size vs encounter, single-winter checks). Dauphin only |
| `run_woods_exclusion.py`, `reference/dauphin_island_woods.geojson` | Trend with the hand-drawn woods polygon removed |
| `make_verification_sample.py` | Blind 120-location sample for hand labelling (`data/verification/`, not yet labelled) |
| `_paths.py` | Lets these files import the main modules from `src/` and keeps their outputs separate |

Run anything here from this folder, e.g. `cd src/beach_method && ../../.venv/bin/python make_habitat_report.py`.

Map data © OpenStreetMap contributors, ODbL (https://www.openstreetmap.org/copyright). Outputs contain eBird location data; keep them within the team.
