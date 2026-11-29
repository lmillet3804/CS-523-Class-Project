"""Imported first by every file in this folder: makes the main modules in src/ importable and sends
this folder's outputs to results/sanderling/beach_method/ so they stay apart from the main pipeline's."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import sanderling_pipeline as sp  # noqa: E402

sp.RESULTS_DIR = sp.RESULTS_DIR / "beach_method"
