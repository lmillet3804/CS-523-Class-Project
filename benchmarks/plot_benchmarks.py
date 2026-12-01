"""Scaling figure and tables from a run_benchmarks.py timing file.

    python benchmarks/plot_benchmarks.py benchmarks/results/macbook-air-m3.json

Writes results/figures/benchmark_scaling.png and prints the stage and Dask tables used in the report.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
NB_COLORS = {"02": "#0072B2", "03": "#E69F00", "04": "#009E73", "05": "#CC79A7"}   # Okabe-Ito
NB_NAMES = {"02": "02 trend model", "03": "03 bias ladder", "04": "04 validation", "05": "05 Ontario"}
NICE = lambda s: " ".join(w.capitalize() for w in s.split("_")).replace("Double Crested", "Double-crested").replace(
    "Red Winged", "Red-winged")


def load(path: Path):
    r = json.loads(path.read_text())
    stages = pd.DataFrame([{k: v for k, v in s.items() if k != "dask"} for s in r["stages"]])
    rows = []
    for s in r["stages"]:
        if "dask" in s:
            w = int(s["stage"].split("_")[1])
            rows += [{"workers": w, **x} for x in s["dask"]["notebooks"]]
    return r, stages, pd.DataFrame(rows)


def dask_table(stages: pd.DataFrame, nbs: pd.DataFrame) -> pd.DataFrame:
    d = stages[stages.stage.str.startswith("dask_")].copy()
    d["workers"] = d.stage.str.split("_").str[1].astype(int)
    d = d.sort_values("workers")
    serial = d.loc[d.workers == 1, "wall_seconds"].iloc[0]
    d["speedup"] = serial / d.wall_seconds
    d["efficiency"] = d.speedup / d.workers
    busy = nbs.groupby("workers")["seconds"].sum()
    d["notebook_seconds"] = d.workers.map(busy)
    d["slowdown_per_notebook"] = d.notebook_seconds / busy.loc[1]
    longest = nbs.groupby(["workers", "species"])["seconds"].sum().groupby("workers").max()
    d["longest_species_s"] = d.workers.map(longest)
    return d[["workers", "wall_seconds", "speedup", "efficiency", "peak_rss_mib", "notebook_seconds",
              "slowdown_per_notebook", "longest_species_s"]]


def figure(d: pd.DataFrame, nbs: pd.DataFrame, out: Path) -> None:
    sns.set_theme(style="whitegrid", font="DejaVu Sans", rc={"grid.color": "#e6e6e6", "axes.edgecolor": "#bbbbbb"})
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1, 1.35]})

    w = d.workers.to_numpy()
    a.plot(w, w, ls="--", lw=1.5, color="#999999", zorder=1)
    a.text(5.6, 6.1, "ideal", color="#666666", fontsize=10, rotation=38)
    a.plot(w, d.speedup, lw=2, color="#0072B2", marker="o", ms=8, mec="white", mew=2, zorder=3)
    for x, y, t in zip(w, d.speedup, d.wall_seconds):
        right = x < 8
        a.annotate(f"{y:.2f}×  ({t / 60:.0f} min)", (x, y), textcoords="offset points",
                   xytext=(10, -16) if right else (-4, 12), ha="left" if right else "right", fontsize=9.5, color="#333333")
    a.set(xticks=w, xlim=(0.5, 8.5), ylim=(0, 8.5), xlabel="Dask worker processes",
          ylabel="Speed-up over 1 worker")
    a.set_title("a. 14 species, notebooks 02–05", loc="left", fontsize=12, fontweight="bold")

    t = nbs[nbs.workers == 1].pivot_table(index="species", columns="notebook", values="seconds", aggfunc="sum").fillna(0)
    t = t.loc[t.sum(axis=1).sort_values().index]
    left = pd.Series(0.0, index=t.index)
    for nb in ["02", "03", "04", "05"]:
        b.barh([NICE(s) for s in t.index], t[nb] / 60, left=left / 60, color=NB_COLORS[nb], label=NB_NAMES[nb],
               height=0.72, edgecolor="white", linewidth=1.5)
        left += t[nb]
    b.set(xlabel="Minutes on 1 worker", ylabel="")
    b.tick_params(axis="y", labelsize=9.5)
    b.grid(axis="y", visible=False)
    b.legend(loc="lower right", frameon=False, fontsize=9.5)
    b.set_title("b. Serial time per species", loc="left", fontsize=12, fontweight="bold")
    sns.despine(fig)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print("wrote", out)


def main(argv):
    path = Path(argv[0]) if argv else ROOT / "benchmarks" / "results" / "macbook-air-m3.json"
    r, stages, nbs = load(path)
    d = dask_table(stages, nbs)
    pd.set_option("display.width", 200)
    print(stages[["stage", "wall_seconds", "peak_rss_mib", "max_processes", "exit_code"]].to_string(index=False))
    print(d.round(2).to_string(index=False))
    figure(d, nbs, ROOT / "results" / "figures" / "benchmark_scaling.png")


if __name__ == "__main__":
    main(sys.argv[1:])
