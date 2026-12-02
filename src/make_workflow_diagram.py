"""End-to-end workflow diagram for the report: raw eBird download -> analysis -> validation.

    python src/make_workflow_diagram.py        # writes results/figures/workflow.png
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "figures" / "workflow.png"

INK, MUTED = "#222222", "#555555"
DATA_FILL, DATA_EDGE = "#EEEEEE", "#9E9E9E"          # data stores and inputs
STEP_FILL, STEP_EDGE = "#FFFFFF", "#0072B2"          # processing steps
DASK_FILL = "#EAF2FB"
END_FILL, END_EDGE = "#FCEBD9", "#D55E00"            # final validation


def box(ax, x, y, w, h, title, body="", kind="step"):
    fill, edge = {"data": (DATA_FILL, DATA_EDGE), "step": (STEP_FILL, STEP_EDGE),
                  "end": (END_FILL, END_EDGE)}[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=fill, ec=edge, lw=1.6 if kind != "data" else 1.1, zorder=2))
    ty = y + h - 0.2 if body else y + h / 2
    ax.text(x + w / 2, ty, title, ha="center", va="top" if body else "center", fontsize=10.5,
            fontweight="bold", color=INK, zorder=3)
    if body:
        ax.text(x + w / 2, y + h - 0.52, body, ha="center", va="top", fontsize=8.6, color=MUTED,
                linespacing=1.35, zorder=3)
    return (x, y, w, h)


def arrow(ax, a, b, side_a="bottom", side_b="top", rad=0.0):
    def anchor(bx, side):
        x, y, w, h = bx
        return {"bottom": (x + w / 2, y), "top": (x + w / 2, y + h), "left": (x, y + h / 2),
                "right": (x + w, y + h / 2)}[side]
    ax.add_patch(FancyArrowPatch(anchor(a, side_a), anchor(b, side_b), arrowstyle="-|>", mutation_scale=13,
                                 lw=1.3, color="#444444", connectionstyle=f"arc3,rad={rad}", zorder=1,
                                 shrinkA=2, shrinkB=2))


def main():
    fig, ax = plt.subplots(figsize=(10, 11.2))
    ax.set(xlim=(0, 10), ylim=(0, 11.2))
    ax.axis("off")

    # 1-3. Alabama path (left) and Ontario path (right column)
    L, LW, R, RW = 2.75, 4.3, 7.4, 2.3
    al = box(ax, L, 9.85, LW, 1.15, "eBird Basic Dataset: Alabama",
             "state download (Aug 2026 release)\n9.44 M sightings (3.7 GB TSV)\n+ sampling-event file: 708,063 checklists",
             "data")
    on = box(ax, R, 9.85, RW, 1.15, "eBird: Ontario",
             "Oct 2026 release, sightings\n+ sampling-event file\n(for RQ4)", "data")
    al_db = box(ax, L, 8.45, LW, 0.95, "Load into DuckDB", "TSV → typed table ebd (448 MB, 52 columns)")
    on_db = box(ax, R, 8.45, RW, 0.95, "Load into DuckDB", "TSV → table ebd (5.5 GB)")
    ext = box(ax, 0.3, 6.35, 2.1, 1.55, "Other inputs",
              "NOAA hourly tide\nAudubon CBC counts\nOpenStreetMap\nshoreline", "data")
    nb01 = box(ax, L, 6.35, LW, 1.55, "01  Build study database",
               "study box, complete checklists, Stationary/\nTraveling, effort recorded, one copy per\nshared group;"
               " habitat zones, tide, skill\n→ dauphin_island.duckdb: 31,488 checklists")
    on_sites = box(ax, R, 6.35, RW, 1.55, "Build Ontario sites",
                   "ontario_process:\n3 stopover sites\n+ Ontario ISS table")
    arrow(ax, al, al_db)
    arrow(ax, on, on_db)
    arrow(ax, al_db, nb01)
    arrow(ax, on_db, on_sites)
    arrow(ax, ext, nb01, "right", "left")

    # 4. Dask: one task per species
    ax.add_patch(FancyBboxPatch((0.3, 2.75), 9.4, 3.05, boxstyle="round,pad=0,rounding_size=0.15",
                                fc=DASK_FILL, ec=STEP_EDGE, lw=1.0, ls=(0, (4, 3)), zorder=0))
    ax.text(0.5, 5.62, "Dask local cluster: one task per species (14)", fontsize=9.8, fontweight="bold",
            color=STEP_EDGE, va="top")
    ax.text(0.5, 5.33, "settings for each species from species_profiles.py", fontsize=8.6, color=MUTED, va="top")
    w, gap, y0, h = 2.12, 0.21, 2.95, 2.15
    xs = [0.5 + i * (w + gap) for i in range(4)]
    nb02 = box(ax, xs[0], y0, w, h, "02  Trend model",
               "season, habitat and\neffort filters;\nhurdle GLM (logistic ×\nnegative binomial);\n"
               "200 observer-bootstrap\ndraws, subsampled\n→ % per year", "step")
    nb03 = box(ax, xs[1], y0, w, h, "03  Bias ladder",
               "naive N0, N1 →\nfull model M6,\none correction\nat a time;\ndrop-one covariates;\n"
               "sensitivity variants", "step")
    nb04 = box(ax, xs[2], y0, w, h, "04  Validation",
               "Dauphin Island CBC,\nCBC Trend Viewer,\nBBS, NatureCounts,\nshorebird surveys\n(ISS, Smith 2023)",
               "step")
    nb05 = box(ax, xs[3], y0, w, h, "05  Northern sites",
               "same pipeline at\n3 Ontario sites\n+ Ontario ISS\n(5 species with\na Gulf-coast link)",
               "step")
    for a, b in ((nb02, nb03), (nb03, nb04), (nb04, nb05)):
        arrow(ax, a, b, "right", "left")
    arrow(ax, nb01, (L, 5.8, LW, 0.0))                 # into the Dask cluster
    arrow(ax, on_sites, nb05)

    # 5. cross-species summary and validation
    summ = box(ax, 1.6, 1.35, 6.8, 0.95, "Cross-species summary",
               "trend table and forest plot; false-discovery-rate control; chance check", "step")
    end = box(ax, 1.6, 0.05, 6.8, 0.95, "Validated trends (Section 4)",
              "agreement with CBC, published and NatureCounts trends, Ontario; 4 of 14 significant",
              "end")
    arrow(ax, (0.3, 2.75, 9.4, 3.05), summ)
    arrow(ax, summ, end)

    fig.savefig(OUT, dpi=200, bbox_inches="tight", facecolor="white")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
