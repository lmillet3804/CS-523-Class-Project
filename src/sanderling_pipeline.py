"""Old name of trend_pipeline.py, kept so `import sanderling_pipeline as sp` still works.

It is the same module object, so setting sp.RESULTS_DIR here changes it for trend_pipeline too.
"""
import sys

import trend_pipeline

sys.modules[__name__] = trend_pipeline
