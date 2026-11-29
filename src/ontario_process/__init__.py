"""Northern (Ontario) comparison for the trend pipeline. Called from 05_northern_comparison.ipynb.

    sites.py     which places, and how their locality names map to habitat and zones
    build.py     raw eBird DuckDB + sampling file -> one checklist table per site (notebook 01's steps)
    analysis.py  run the shared pipeline per site, and the sample-size experiment

All filtering and modelling is done by ../trend_pipeline.py, the same code notebooks 02-04 use.
"""
from .analysis import iss_reference, load_dauphin, load_site, run_site, sample_size_experiment
from .build import build_site, compare_with_notebook01
from .sites import ONTARIO_ISS, SITES, Site
