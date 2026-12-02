"""Slide figures for the final presentation, drawn from the aggregate CSVs in results/.

Run from the repo root:  python src/make_slide_figures.py
Writes PNGs to results/figures/. Needs pandas, numpy, matplotlib, seaborn.
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = RES / "figures"
OUT.mkdir(parents=True, exist_ok=True)

# Palette shared with the slides: one color per species group (Okabe-Ito based, colorblind safe)
GROUP = {"beach": "#D55E00", "all": "#0072B2", "woodland + town": "#009E73"}
GROUP_LABEL = {"beach": "Beach species", "all": "All habitats", "woodland + town": "Woodland and town"}
INK, MUTED, GRID = "#212121", "#6B6B6B", "#E3E3E3"
NAIVE, CLEAN, MODEL = "#9E9E9E", "#E69F00", "#0072B2"
CBC = "#555555"

sns.set_theme(
    style="whitegrid",
    font="serif",
    rc={
        "font.serif": ["Georgia", "DejaVu Serif"],
        "font.size": 15,
        "axes.titlesize": 17,
        "axes.labelsize": 15,
        "xtick.labelsize": 13,
        "ytick.labelsize": 13,
        "legend.fontsize": 13,
        "axes.edgecolor": "#BDBDBD",
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "grid.color": GRID,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
        "figure.facecolor": "white",
    },
)

SLUG = {
    "Sanderling": "sanderling", "Dunlin": "dunlin", "Laughing Gull": "laughing_gull",
    "Brown Pelican": "brown_pelican", "Royal Tern": "royal_tern",
    "Double-crested Cormorant": "double_crested_cormorant", "Great Blue Heron": "great_blue_heron",
    "Osprey": "osprey", "Red-winged Blackbird": "red_winged_blackbird",
    "European Starling": "european_starling", "Northern Mockingbird": "northern_mockingbird",
    "Northern Cardinal": "northern_cardinal", "Blue Jay": "blue_jay", "Mourning Dove": "mourning_dove",
}

trends = pd.read_csv(RES / "summary" / "species_trends.csv")


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote", OUT / name)


# 1. Study-area outline -------------------------------------------------------
def fig_island():
    g = json.loads((ROOT / "src/reference/study_area_island_only.geojson").read_text())
    ring = np.array(g["features"][0]["geometry"]["coordinates"][0])
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.add_patch(Polygon(ring, closed=True, facecolor="#F3E3C3", edgecolor="#8A6D3B", lw=1.5))
    ax.set_xlim(ring[:, 0].min() - 0.01, ring[:, 0].max() + 0.01)
    ax.set_ylim(ring[:, 1].min() - 0.012, ring[:, 1].max() + 0.012)
    ax.set_aspect(1 / np.cos(np.deg2rad(30.25)))
    ax.set_facecolor("#DCEAF7")
    ax.grid(False)
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.text(0.02, 0.92, "Mobile Bay / Mississippi Sound", transform=ax.transAxes, color="#4A6C8C", fontsize=13, style="italic")
    ax.text(0.98, 0.06, "Gulf of Mexico", transform=ax.transAxes, ha="right", color="#4A6C8C", fontsize=13, style="italic")
    save(fig, "island_outline.png")


# 2. The naive trap: totals rise with effort, the per-checklist rate falls ----------------
def fig_naive_trap():
    steps = pd.read_csv(RES / "sanderling" / "stage3_step_annual_index.csv")
    eff = pd.read_csv(RES / "osprey" / "stage2_year_counts.csv")  # all-habitat winter checklists
    eff = eff[eff.kept]
    n0 = steps[steps.step == "N0"]
    n1 = steps[steps.step == "N1"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    panels = [
        (axes[0], eff.season_year, eff.n_checklists, NAIVE, "Winter checklists", "Birding effort grew ~6×"),
        (axes[1], n0.season_year, n0["index"], NAIVE, "Sanderlings reported", "Total count: +1.8% / yr"),
        (axes[2], n1.season_year, n1["index"], "#D55E00", "Sanderlings per checklist", "Per checklist: −12.1% / yr"),
    ]
    for ax, x, y, c, ylab, title in panels:
        ax.plot(x, y, color=c, lw=2.5, marker="o", ms=7, mec="white", mew=1.5)
        ax.set_title(title, loc="left", fontweight="bold", fontsize=18)
        ax.set_ylabel(ylab, fontsize=16)
        ax.tick_params(labelsize=14)
        ax.set_ylim(0, None)
        ax.set_xticks([2012, 2016, 2020, 2024])
    fig.tight_layout(w_pad=3)
    save(fig, "naive_trap.png")


# 2b. The same three panels for spring, with observer-bootstrap bands ----------------------
def fig_naive_trap_spring():
    """Needs results/sanderling/stage3_spring_naive_*.csv from src/spring_naive_intervals.py."""
    d = RES / "sanderling"
    if not (d / "stage3_spring_naive_summary.csv").exists():
        print("skip naive_trap_spring.png: run src/spring_naive_intervals.py first")
        return
    summ = pd.read_csv(d / "stage3_spring_naive_summary.csv").set_index("step")
    ann = pd.read_csv(d / "stage3_spring_naive_annual_index.csv")
    n0, n1 = ann[ann.step == "N0"], ann[ann.step == "N1"]
    growth = n1.n_checklists.iloc[-1] / n1.n_checklists.iloc[0]

    def head(label, code):
        s = summ.loc[code]
        return f"{label}: {s.pct_per_year:+.1f}% / yr".replace("-", "−")

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
    ax = axes[0]
    ax.plot(n1.season_year, n1.n_checklists, color=NAIVE, lw=2.5, marker="o", ms=7, mec="white", mew=1.5)
    ax.set_title(f"Birding effort grew ~{growth:.0f}×", loc="left", fontweight="bold", fontsize=18)
    ax.set_ylabel("Spring checklists", fontsize=16)
    c2020 = n1.set_index("season_year").n_checklists.get(2020)
    if c2020 is not None:
        ax.annotate("2020: COVID", (2020, c2020), xytext=(2013, c2020 + 1300), fontsize=12, color=MUTED,
                    arrowprops=dict(arrowstyle="-", color="#9E9E9E"))
    for ax, a, code, color, ylab, label in [
        (axes[1], n0, "N0", NAIVE, "Sanderlings reported", "Total count"),
        (axes[2], n1, "N1", "#D55E00", "Sanderlings per checklist", "Per checklist"),
    ]:
        ax.fill_between(a.season_year, a.index_lo, a.index_hi, color=color, alpha=0.18, lw=0)
        ax.plot(a.season_year, a["index"], color=color, lw=2.5, marker="o", ms=7, mec="white", mew=1.5)
        b = np.polyfit(a.season_year, np.log(a["index"]), 1)
        xs = np.array([a.season_year.min(), a.season_year.max()])
        ax.plot(xs, np.exp(np.polyval(b, xs)), color=color, lw=1.5, ls="--")
        ax.set_title(head(label, code), loc="left", fontweight="bold", fontsize=18)
        ax.set_ylabel(ylab, fontsize=16)
    for ax in axes:
        ax.tick_params(labelsize=14)
        ax.set_ylim(0, None)
        ax.set_xticks([2012, 2016, 2020, 2024])
    fig.tight_layout(w_pad=3)
    save(fig, "naive_trap_spring.png")


# 3. Filter funnel ------------------------------------------------------------
def fig_funnel():
    steps = [
        ("Alabama checklists", 708_063),
        ("In the study box", 51_987),
        ("Complete", 43_716),
        ("Stationary or Traveling", 42_557),
        ("Effort recorded", 42_505),
        ("Shared copies merged", 31_488),
    ]
    df = pd.DataFrame(steps, columns=["step", "n"])
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    colors = ["#BDBDBD"] + ["#8FB3E8"] * 4 + ["#0072B2"]
    ax.barh(df.step, df.n, color=colors, height=0.68)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlim(10_000, 2_500_000)
    for i, n in enumerate(df.n):
        ax.text(n * 1.08, i, f"{n:,}", va="center", fontsize=14, color=INK, fontweight="bold" if i in (0, 5) else None)
    ax.set_xlabel("Checklists (log scale)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=14, colors=INK)
    save(fig, "filter_funnel.png")


# 4. Bias ladder for Sanderling ---------------------------------------------------
LADDER_LABEL = {
    "N0": "Total count", "N1": "Per checklist", "N2": "+ effort caps", "N3": "+ beach only",
    "N4": "− structured surveys", "M1": "Hurdle model, year only", "M2": "+ effort covariates",
    "M3": "+ season day, zone", "M4": "+ time, weekend, tide", "M5": "+ observer skill",
    "M6": "+ stratified subsampling",
}


def fig_ladder(season=None):
    """Winter ladder from notebook 03; another season from src/season_ladder.py (stage3_<season>_step_*)."""
    name = "stage3_step_summary.csv" if season is None else f"stage3_{season}_step_summary.csv"
    if not (RES / "sanderling" / name).exists():
        print(f"skip {season} ladder: run src/season_ladder.py --season {season} first")
        return
    d = pd.read_csv(RES / "sanderling" / name)
    d["label"] = d.step.map(LADDER_LABEL)
    if season:
        d.loc[d.step == "M3", "label"] = f"+ day of {season}, zone"
    d["color"] = [NAIVE if s == "N0" else CLEAN if s.startswith("N") else MODEL for s in d.step]
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    y = np.arange(len(d))
    ax.axvline(0, color="#9E9E9E", lw=1.2, zorder=1)
    for yi, r in zip(y, d.itertuples()):
        ax.plot([r.ci_lo, r.ci_hi], [yi, yi], color=r.color, lw=3, alpha=0.45, solid_capstyle="round", zorder=2)
        ax.scatter(r.pct_per_year, yi, s=110, color=r.color, edgecolor="white", lw=1.5, zorder=3)
        ax.text(r.ci_hi + 0.6, yi, f"{r.pct_per_year:+.1f}", va="center", fontsize=13, color=INK)
    ax.set_yticks(y, [f"{s}  {l}" for s, l in zip(d.step, d.label)])
    ax.tick_params(axis="y", colors=INK, labelsize=13)
    ax.invert_yaxis()
    ax.axhspan(-0.5, 0.5, color="#F2F2F2", zorder=0)
    ax.axhspan(4.5, 10.5, color="#EEF4FC", zorder=0)
    ax.set_xlabel(f"Sanderling {season + ' ' if season else ''}trend, % per year (95% interval)")
    ax.set_xlim(-16, 12) if season is None else ax.set_xlim(min(-16, d.ci_lo.min() - 1), max(12, d.ci_hi.max() + 4))
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="", color=NAIVE, ms=10, label="Naive"),
        Line2D([], [], marker="o", ls="", color=CLEAN, ms=10, label="Data cleaning"),
        Line2D([], [], marker="o", ls="", color=MODEL, ms=10, label="Model terms"),
    ], loc="lower right", frameon=False)
    save(fig, "sanderling_ladder.png" if season is None else f"sanderling_ladder_{season}.png")


# 5. Yearly index with the CBC overlaid (Sanderling, Dunlin) -----------------------------
def fig_index_cbc():
    cbc = pd.read_csv(ROOT / "data" / "cbc_dauphin_island_species.csv")
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.8), sharey=True)
    for ax, sp in zip(axes, ["Sanderling", "Dunlin"]):
        a = pd.read_csv(RES / SLUG[sp] / "stage2_annual_index.csv")
        m = a["index"].mean()
        ax.fill_between(a.season_year, a.index_lo / m, np.minimum(a.index_hi / m, 4.2), color=GROUP["beach"], alpha=0.16, lw=0)
        ax.plot(a.season_year, a["index"] / m, color=GROUP["beach"], lw=2.5, marker="o", ms=7, mec="white", mew=1.5, label="eBird pipeline")
        b = np.polyfit(a.season_year, np.log(a["index"] / m), 1)
        xs = np.array([a.season_year.min(), a.season_year.max()])
        ax.plot(xs, np.exp(np.polyval(b, xs)), color=GROUP["beach"], lw=1.5, ls="--")
        c = cbc[(cbc.common_name == sp) & cbc.season_year.between(a.season_year.min(), a.season_year.max())].copy()
        c["rate"] = c["count"] / c.party_hours
        c["rel"] = c.rate / c.rate.mean()
        ax.plot(c.season_year, c.rel, color=CBC, lw=2, marker="s", ms=6, mfc="white", label="Christmas Bird Count (per party-hour)")
        t = trends.set_index("species").loc[sp]
        ax.set_title(f"{sp}: {t.pct_per_year:+.1f}% / yr  (CBC {t.cbc_circle_pct:+.1f}%)", loc="left", fontweight="bold")
        ax.set_xticks([2012, 2016, 2020, 2024])
        ax.set_ylim(0, 4.2)
    axes[0].set_ylabel("Index ÷ its mean")
    axes[0].legend(loc="upper right", frameon=False)
    fig.tight_layout(w_pad=3)
    save(fig, "index_vs_cbc.png")


# 6. Forest plot, 14 species --------------------------------------------------------
def fig_forest():
    d = trends.sort_values("pct_per_year").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7, 4.9))
    ax.axvline(0, color="#9E9E9E", lw=1.2)
    for i, r in d.iterrows():
        c = GROUP[r.habitat]
        sig = bool(r.survives_fdr_5pct)
        ax.plot([r.ci_lo, r.ci_hi], [i, i], color=c, lw=3, alpha=0.9 if sig else 0.35, solid_capstyle="round")
        ax.scatter(r.pct_per_year, i, s=130 if sig else 80, color=c if sig else "white", edgecolor=c, lw=2, zorder=3)
        ax.scatter(r.cbc_circle_pct, i, marker="D", s=40, color=CBC, zorder=4, alpha=0.8)
        if sig:
            ax.text(r.ci_hi + 0.8, i, f"{r.pct_per_year:+.1f}", va="center", fontsize=13, fontweight="bold")
    ax.set_yticks(range(len(d)), d.species)
    for lab, r in zip(ax.get_yticklabels(), d.itertuples()):
        lab.set_color(INK)
        if r.survives_fdr_5pct:
            lab.set_fontweight("bold")
    ax.set_xlabel("Winter trend, % per year (95% interval)")
    ax.grid(axis="y", visible=False)
    handles = [Line2D([], [], marker="o", ls="-", color=c, lw=3, ms=9, label=GROUP_LABEL[k]) for k, c in GROUP.items()]
    handles += [Line2D([], [], marker="D", ls="", color=CBC, ms=7, label="Dauphin Island CBC"),
                Line2D([], [], marker="o", ls="", mfc="white", mec=MUTED, mew=2, ms=9, label="Interval includes 0")]
    ax.legend(handles=handles, loc="upper left", frameon=True, facecolor="white", edgecolor="white", fontsize=12)
    save(fig, "forest_14_species.png")


# 7. Naive vs corrected slope chart --------------------------------------------------
def fig_slope():
    rows = []
    for sp, slug in SLUG.items():
        s = pd.read_csv(RES / slug / "stage3_step_summary.csv").set_index("step")
        rows.append((sp, trends.set_index("species").loc[sp, "habitat"], s.loc["N0", "pct_per_year"], s.loc["M6", "pct_per_year"]))
    d = pd.DataFrame(rows, columns=["species", "habitat", "naive", "corrected"])
    fig, ax = plt.subplots(figsize=(6.3, 4.6))
    ax.axhspan(-4, 4, color="#F0F0F0", zorder=0)
    ax.text(0.5, 3.4, "within ±4% of zero", ha="center", va="top", color=MUTED, fontsize=12, style="italic")
    ax.axhline(0, color="#9E9E9E", lw=1)
    focus = {"Sanderling", "Dunlin"}
    for r in d.itertuples():
        hi = r.species in focus
        c = GROUP[r.habitat] if hi else "#B0B0B0"
        ax.plot([0, 1], [r.naive, r.corrected], color=c, lw=3 if hi else 1.5, marker="o", ms=8 if hi else 6, zorder=3 if hi else 2)
        if hi:
            ax.text(1.04, r.corrected, f"{r.species} {r.corrected:+.1f}", va="center", color=INK, fontsize=13, fontweight="bold")
            ax.text(-0.04, r.naive, f"{r.naive:+.1f}", va="center", ha="right", color=INK, fontsize=13)
    up = (d.naive > 0).sum()
    ax.set_xticks([0, 1], ["Naive\n(total count)", "Corrected\n(full pipeline)"])
    ax.tick_params(axis="x", labelsize=14, colors=INK)
    ax.set_xlim(-0.35, 1.6)
    ax.set_ylabel("% per year")
    ax.grid(axis="x", visible=False)
    ax.set_title(f"{up} of 14 species look like they increase before correction", loc="left", fontsize=15)
    save(fig, "naive_vs_corrected.png")
    return d


# 8. Ontario comparison ------------------------------------------------------------
def fig_ontario():
    sites = ["Presqu'ile (Lake Ontario)", "Hamilton beach strip (Lake Ontario)", "Rondeau (Lake Erie)"]
    short = {sites[0]: "Presqu'ile", sites[1]: "Hamilton", sites[2]: "Rondeau"}
    colors = {"Dauphin Island (winter)": "#212121", "Presqu'ile": "#56B4E9", "Hamilton": "#CC79A7", "Rondeau": "#E69F00"}
    rows = []
    for sp in ["Sanderling", "Dunlin", "Double-crested Cormorant", "Great Blue Heron", "Red-winged Blackbird"]:
        t = trends.set_index("species").loc[sp]
        rows.append((sp, "Dauphin Island (winter)", t.pct_per_year, t.ci_lo, t.ci_hi))
        st = pd.read_csv(RES / SLUG[sp] / "stage5_site_trends.csv")
        rule = "shore 200 m" if t.habitat == "beach" else "all habitats"
        for s in sites:
            r = st[(st.site == s) & (st.rule == rule) & (st.season == "fall")]
            if len(r) and pd.notna(r.pct_per_year.iloc[0]):
                r = r.iloc[0]
                rows.append((sp, short[s], r.pct_per_year, r.ci_lo, r.ci_hi))
    rows.append(("Sanderling", "Ontario ISS (pooled)", -12.0, -20.8, 1.4))
    colors["Ontario ISS (pooled)"] = "#009E73"
    d = pd.DataFrame(rows, columns=["species", "site", "pct", "lo", "hi"])
    order = list(dict.fromkeys(d.species))
    offs = {k: o for k, o in zip(colors, [-0.3, -0.15, 0, 0.15, 0.3])}
    fig, ax = plt.subplots(figsize=(7.4, 4.7))
    ax.axvline(0, color="#9E9E9E", lw=1.2)
    for r in d.itertuples():
        y = order.index(r.species) + offs[r.site]
        ref = r.site.startswith("Dauphin")
        ax.plot([r.lo, r.hi], [y, y], color=colors[r.site], lw=2.5, alpha=0.5)
        ax.scatter(r.pct, y, color=colors[r.site], marker="D" if ref else "o", s=90 if ref else 70, edgecolor="white", lw=1.2, zorder=3)
    ax.set_yticks(range(len(order)), [s.replace("Double-crested ", "D.-c. ") for s in order])
    ax.tick_params(axis="y", colors=INK, labelsize=14)
    ax.invert_yaxis()
    for i in range(len(order) - 1):
        ax.axhline(i + 0.5, color=GRID, lw=1)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Trend, % per year (95% interval). Ontario sites: fall migration")
    ax.set_xlim(-40, 22)
    handles = [Line2D([], [], marker="D" if k.startswith("Dauphin") else "o", ls="", color=c, ms=9, label=k) for k, c in colors.items()]
    ax.legend(handles=handles, loc="lower left", frameon=True, facecolor="white", edgecolor="white", fontsize=12)
    save(fig, "ontario_comparison.png")


# 9. NatureCounts comparison ---------------------------------------------------------
NC_SHORT = {"PRISM": "Shorebird surveys", "BBS": "Breeding Bird Survey", "CBC": "Christmas Bird Count"}


def naturecounts_comparison():
    """One State of Canada's Birds (NatureCounts) trend per species beside ours.

    Pick order: a recent period (starting 2004 or later, overlapping our 2012-2026), then winter, then a
    broad region (Canada, North America, Continental) over a single site; single hawkwatch sites are left out.
    """
    nc = pd.read_csv(ROOT / "src" / "reference" / "published_trends.csv")
    nc = nc[nc.source.str.startswith("NatureCounts") & nc.pct_per_year.notna()].copy()
    nc["start"] = nc.period.str[:4].astype(int)
    nc["survey"] = nc.notes.str.extract(r"survey=(\w+)", expand=False)
    nc = nc[nc.survey != "RPI"]
    nc["recent"] = nc.start >= 2004
    nc["winter"] = nc.season.str.lower() == "winter"
    nc["broad"] = nc.region.isin(["Canada", "North America", "Continental"])
    nc = nc.sort_values(["species", "recent", "winter", "broad", "start"], ascending=[True, False, False, False, False])
    pick = nc.groupby("species").head(1)[["species", "survey", "region", "season", "period", "pct_per_year", "ci_lo", "ci_hi", "url"]]
    d = trends[["species", "habitat", "pct_per_year", "ci_lo", "ci_hi", "survives_fdr_5pct"]].merge(
        pick, on="species", how="left", suffixes=("", "_nc"))
    has = d.pct_per_year_nc.notna()
    d["same_direction"] = np.where(has, np.sign(d.pct_per_year) == np.sign(d.pct_per_year_nc), np.nan)
    d["intervals_overlap"] = np.where(has, (d.ci_lo <= d.ci_hi_nc) & (d.ci_lo_nc <= d.ci_hi), np.nan)
    d.to_csv(RES / "summary" / "naturecounts_comparison.csv", index=False)
    return d


NC_NAME = {"Double-crested Cormorant": "Cormorant", "Northern Mockingbird": "Mockingbird",
           "Red-winged Blackbird": "Red-winged Blackbird", "European Starling": "Starling",
           "Northern Cardinal": "Cardinal"}


def fig_naturecounts():
    """One label per species with two interval rows: ours (blue) above NatureCounts (black), each with its
    95% interval. The four species whose trend survives FDR control have bold labels."""
    d = naturecounts_comparison().dropna(subset=["pct_per_year_nc"]).sort_values("pct_per_year", ascending=False)
    d = d.reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.8, 7.4))
    ax.axvline(0, color="#9E9E9E", lw=1.2, zorder=1)
    off = 0.2                                   # ours sits just above the species line, NatureCounts just below
    for i, r in d.iterrows():
        y = -i
        if i % 2 == 0:
            ax.axhspan(y - 0.5, y + 0.5, color="#F3F3F3", zorder=0, lw=0)
        for dy, est, lo, hi, color, marker in [
                (off, r.pct_per_year, r.ci_lo, r.ci_hi, MODEL, "o"),
                (-off, r.pct_per_year_nc, r.ci_lo_nc, r.ci_hi_nc, INK, "D")]:
            ax.plot([lo, hi], [y + dy] * 2, color=color, lw=2.6, solid_capstyle="round", zorder=2)
            ax.scatter(est, y + dy, marker=marker, s=80 if marker == "o" else 55, color=color, zorder=3)
    ax.set_yticks([-i for i in range(len(d))], [NC_NAME.get(sp, sp) for sp in d.species])
    for lab, sig in zip(ax.get_yticklabels(), d.survives_fdr_5pct):
        lab.set_fontsize(16)
        lab.set_color(INK)
        lab.set_fontweight("bold" if sig else "normal")
    ax.set_ylim(-len(d) + 0.5, 0.5)
    ax.set_xlabel("Trend, % per year (95% interval)", fontsize=17)
    ax.tick_params(axis="x", labelsize=15)
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Line2D([], [], marker="o", ls="-", lw=2.6, color=MODEL, ms=9, label="Dauphin Island (ours)"),
                       Line2D([], [], marker="D", ls="-", lw=2.6, color=INK, ms=7, label="NatureCounts")],
              loc="upper center", bbox_to_anchor=(0.4, -0.1), ncol=2, frameon=False, fontsize=15)
    save(fig, "naturecounts_comparison.png")
    return d


if __name__ == "__main__":
    fig_naive_trap()
    fig_naive_trap_spring()
    fig_funnel()
    fig_ladder()
    fig_ladder("spring")
    fig_index_cbc()
    fig_forest()
    d = fig_slope()
    print(d.round(1).to_string())
    fig_ontario()
    fig_naturecounts()
