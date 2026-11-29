"""Map the checklists that fall outside the study-area polygon, coloured by category.

    python src/plot_polygon_outliers.py

Reads src/reference/dauphin_polygon.geojson and the notebook 01 database. Writes
results/sanderling/polygon_outliers.png and polygon_outliers.csv (one row per location and category).
"""
from __future__ import annotations

import json

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.path import Path as MplPath

import trend_pipeline as sp

INK, MUTED, GRID, INSIDE = "#1a1a1a", "#666666", "#e6e6e6", "#c4c4c4"
# name -> (colour, marker, relative size). Mutually exclusive; drawn in this order, rarest on top.
CATEGORIES = {
    "Other checklist, no Sanderling": ("#257de0", "o", 1.0),
    "Other checklist, with Sanderling": ("#f47230", "D", 0.65),
    "Winter beach, no Sanderling": ("#00b894", "^", 0.8),
    "Winter beach, with Sanderling": ("#00b894", "*", 2.4),
}


def main() -> None:
    gj = json.loads((sp.REFERENCE_DIR / "dauphin_polygon.geojson").read_text())
    (feature,) = gj["features"]
    assert feature["geometry"]["type"] == "Polygon"
    ring = np.array(feature["geometry"]["coordinates"][0])

    with duckdb.connect(str(sp.DB), read_only=True) as con:
        d = con.sql(f"""SELECT c.locality_id, l.locality, l.lon, l.lat, c.season, c.habitat_class, c.detected
                        FROM ({sp.species_sql("Calidris alba")}) c JOIN locality_habitat l USING (locality_id)""").df()
        total = con.sql("SELECT count(*) FROM checklists").fetchall()[0][0]
    assert len(d) == total, "some checklists have no location"

    d["inside"] = MplPath(ring).contains_points(d[["lon", "lat"]].to_numpy())
    winter_beach = (d.season == "winter") & (d.habitat_class == "beach")
    d["category"] = np.where(winter_beach, "Winter beach", "Other checklist")
    d["category"] += np.where(d.detected == 1, ", with Sanderling", ", no Sanderling")
    out = d[~d.inside]
    table = (out.groupby(["category", "locality_id", "locality", "lon", "lat"], as_index=False)
             .size().rename(columns={"size": "checklists"}))
    counts = out.category.value_counts()
    inside_points = d[d.inside][["lon", "lat"]].drop_duplicates()

    fig, axes = plt.subplots(2, 1, figsize=(12, 10.5), height_ratios=[1, 1.35], dpi=150)
    views = [("Whole study area", (-88.352, -88.045), (30.206, 30.296)),
             ("East end, enlarged", (-88.175, -88.045), (30.206, 30.296))]
    for ax, (title, xlim, ylim) in zip(axes, views):
        ax.scatter(inside_points.lon, inside_points.lat, s=7, c=INSIDE, linewidths=0,
                   label="Location inside the polygon")
        ax.plot(ring[:, 0], ring[:, 1], color=INK, lw=1.4, label="Study-area polygon")
        for name, (colour, marker, rel) in CATEGORIES.items():
            t = table[table.category == name]
            ax.scatter(t.lon, t.lat, s=rel * (45 + 14 * np.sqrt(t.checklists)), c=colour, marker=marker,
                       edgecolors=INK if marker == "*" else "white", linewidths=0.9, zorder=3,
                       label=f"{name} ({counts.get(name, 0):,})")
        ax.set(xlim=xlim, ylim=ylim, title=title)
        ax.title.set(color=INK, fontsize=11, ha="left", position=(0, 1))
        ax.set_aspect(1 / np.cos(np.radians(30.25)), adjustable="datalim")
        ax.grid(color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(colors=MUTED, labelsize=8, length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncols=3, frameon=False, fontsize=9, labelcolor=INK,
               markerscale=0.9)
    fig.suptitle(f"{len(out):,} of {total:,} checklists fall outside the polygon", x=0.06, ha="left",
                 color=INK, fontsize=14)
    fig.text(0.06, 0.945, "Counts in the legend are checklists. A larger marker means more checklists at that "
             "location.\nWinter beach = December to February at a location classed as beach.",
             color=MUTED, fontsize=9, va="top")
    fig.tight_layout(rect=(0, 0.07, 1, 0.91))

    sp.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(sp.RESULTS_DIR / "polygon_outliers.png", facecolor="white")
    table.sort_values(["category", "checklists"], ascending=[True, False]).to_csv(
        sp.RESULTS_DIR / "polygon_outliers.csv", index=False)
    assert counts.sum() == len(out) == table.checklists.sum()
    print(counts.to_string(), f"\ntotal outside {len(out)} of {total}\nwritten to {sp.RESULTS_DIR}")


if __name__ == "__main__":
    main()
