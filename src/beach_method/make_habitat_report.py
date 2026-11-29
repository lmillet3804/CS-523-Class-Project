"""Draw the Dauphin Island beach-rules report from the CSVs written by habitat_report_data.py.

    cd src/beach_method && ../../.venv/bin/python make_habitat_report.py

Writes results/sanderling/beach_method/habitat_rules_report.pdf. Contains eBird location data: do not post publicly.
"""
from __future__ import annotations

import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

import _paths  # noqa: F401  (must come first: finds src/ and redirects outputs)
import trend_pipeline as sp
import shoreline_habitat as sh
from habitat_report_data import rule_masks

R = sp.RESULTS_DIR
OUT = R / "habitat_rules_report.pdf"
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
# validated categorical palette, fixed order (dataviz reference palette)
COL = {"keyword (default)": "#257de0", "sand 200 m": "#f47230", "shore 100 m": "#00b894",
       "shore 200 m": "#f2a600", "shore 400 m": "#ee7fac", "all rules agree": "#008a17", "no beach filter": "#6a4ce2"}
MAIN = ["keyword (default)", "sand 200 m", "shore 200 m", "no beach filter"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c2c2c2",
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.titlecolor": INK,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "lines.linewidth": 2})
PAGE = (8.5, 11)


def text_page(pdf, title, blocks):
    """blocks: list of (kind, text) with kind in 'h' (heading), 'p' (paragraph), 'b' (bullet)."""
    fig = plt.figure(figsize=PAGE)
    y = 0.94
    fig.text(0.08, y, title, fontsize=16, weight="bold", color=INK, va="top")
    y -= 0.055
    for kind, txt in blocks:
        if kind == "h":
            y -= 0.012
            fig.text(0.08, y, txt, fontsize=11.5, weight="bold", color=INK, va="top")
            y -= 0.03
            continue
        width, indent, prefix = (98, 0.08, "") if kind == "p" else (92, 0.10, "•  ")
        lines = textwrap.wrap(txt, width)
        for i, line in enumerate(lines):
            fig.text(indent - (0.015 if (kind == "b" and i == 0) else 0), y, (prefix if i == 0 else "") + line,
                     fontsize=9.5, color=INK, va="top")
            y -= 0.019
        y -= 0.008
    pdf.savefig(fig); plt.close(fig)


def fmt(r):
    return f"{r.pct_per_year:+.1f}% ({r.ci_lo:+.1f} to {r.ci_hi:+.1f})"


def main() -> None:
    tr = pd.read_csv(R / "report_habitat_trends.csv")
    ann = pd.read_csv(R / "report_habitat_annual.csv")
    raw = pd.read_csv(R / "report_habitat_raw_yearly.csv")
    drops = pd.read_csv(R / "report_habitat_drop_one_year.csv")
    pins = pd.read_csv(R / "report_habitat_pins.csv")
    loc = sh.localities("dauphin")
    df = sp.load_species("sanderling")
    T = {(r.season, r.rule): r for r in tr.itertuples()}
    w = lambda rule: T[("winter", rule)]

    with PdfPages(OUT) as pdf:
        # ---------------------------------------------------------------- 1. answers
        kw, sand, s200, nof = (w(r) for r in MAIN)
        hot = pins.set_index("rule").loc["keyword (default)"]
        text_page(pdf, "Dauphin Island: does the beach definition matter?", [
            ("p", "Sanderling winter trend (Dec-Feb), % change per year with 95% interval, under each way of deciding "
                  "which eBird locations count as beach. Same model as notebook 02 throughout; only the beach set changes."),
            ("h", "Main findings"),
            ("b", f"The decline holds under every beach rule: winter estimates run from {tr[tr.season=='winter'].pct_per_year.max():+.1f}% "
                  f"to {tr[tr.season=='winter'].pct_per_year.min():+.1f}% per year, and every 95% interval is below zero (page 7)."),
            ("b", "The decline is mainly in flock size, not in how often Sanderlings are seen. On a standard beach "
                  "checklist the chance of any Sanderling stays around 0.6-0.8 throughout. The expected number when "
                  "seen falls from about 30-45 in 2012-2013 to about 10 in 2024-2026 (page 4)."),
            ("b", "The decline is steepest in the early winters, which rest on only 30-40 checklists each. Fitted on "
                  "2012-2019 alone the keyword trend is about -14% per year; on 2019-2026 about -8%; on 2016-2026 "
                  "about -6%. No single winter drives it: leaving any one out gives -6.4% to -8.0% (page 6)."),
            ("h", "Your questions"),
            ("b", f"Is beach labelling worth doing? It matters less than it looks, because the model already has a "
                  f"habitat zone term. With no beach filter (all checklists, the keyword zones as a covariate) the trend is "
                  f"{fmt(nof)}, against {fmt(kw)} for keyword beaches only. Note that 'no filter' still uses the keyword "
                  "labels, through the zone term. What clearly hurts is calling woods beach: the 200 m shoreline rule "
                  f"puts Shell Mound Park and the Airport into beach zones and gives {fmt(s200)}."),
            ("b", f"Which rule is most accurate? Unknown until the blind hand labels are scored. On present evidence "
                  f"mapped sand ({fmt(sand)}) and the keyword rule match the real beach hotspots best (page 2). "
                  "Mapped sand drops 4 early winters for lack of data."),
            ("b", f"Should you draw a polygon? A polygon around the sand, drawn from satellite imagery without looking "
                  f"at Sanderling data, is a sound outcome-blind rule. It is essentially a hand-corrected 'sand 200 m'. "
                  f"But {hot.at_hotspots:.0%} of winter keyword-beach checklists come from just "
                  f"{int(hot.hotspots_used)} shared hotspots, whose pins often sit in parking lots. So decide those "
                  "hotspots by hand, and use the polygon for personal locations (page 8)."),
            ("b", "Does the trend change year to year? Yes. The yearly index rises and falls (pages 3-5), and the "
                  "headline is a straight line through it. The rate depends on the period chosen (page 6)."),
            ("p", "Pages: 2 map of each rule; 3 yearly index per rule; 4 chance of any vs number seen; 5 data per "
                  "year and raw rate; 6 single-winter and sub-period checks; 7 all trends, winter and fall; "
                  "8 recommendation."),
            ("p", "Contains eBird location data and OpenStreetMap data (© OpenStreetMap contributors, ODbL). "
                  "For the project team only; do not post publicly."),
        ])

        # ---------------------------------------------------------------- 2. map
        masks = rule_masks(loc)
        wc = df[df["season"] == "winter"]["locality_id"].value_counts()
        L = loc.assign(n=loc["locality_id"].map(wc).fillna(0))
        L = L[L["n"] > 0]
        cat = np.select([masks["keyword (default)"].reindex(L.index) & masks["sand 200 m"].reindex(L.index),
                         masks["keyword (default)"].reindex(L.index),
                         masks["sand 200 m"].reindex(L.index),
                         masks["shore 200 m"].reindex(L.index)],
                        ["keyword and sand", "keyword only", "sand only", "shoreline 200 m only"], "no rule")
        cats = {"keyword and sand": "#008a17", "keyword only": "#257de0", "sand only": "#f47230",
                "shoreline 200 m only": "#f2a600", "no rule": "#9a9a9a"}
        fig, axes = plt.subplots(2, 1, figsize=PAGE, gridspec_kw={"height_ratios": [1, 1]})
        for ax, (xlim, ylim, ttl) in zip(axes, [((-88.36, -88.05), (30.20, 30.275), "Whole island"),
                                                ((-88.135, -88.065), (30.225, 30.262), "East end (most checklists)")]):
            for layer, colour, lw in (("shore", "#c2c2c2", 1.0), ("sand", "#e6b800", 1.4)):
                for lines in sh.shapes("dauphin", layer):
                    for line in lines:
                        ax.plot(line[:, 0], line[:, 1], color=colour, lw=lw, zorder=1)
            for c, colour in cats.items():
                s = L[cat == c]
                ax.scatter(s["lon"], s["lat"], s=6 + 60 * np.sqrt(s["n"] / L["n"].max()), color=colour, alpha=0.85,
                           edgecolor="white", linewidth=0.6, label=c, zorder=3 if c != "no rule" else 2)
            ax.set(xlim=xlim, ylim=ylim, title=ttl, xlabel="longitude", ylabel="latitude")
            ax.set_aspect(1 / np.cos(np.radians(30.25))); ax.grid(False)
        big = L.nlargest(9, "n")
        kinds = df.groupby("locality_id")["locality_type"].first()
        for r in big.itertuples():
            if kinds.get(r.locality_id) == "P":
                continue
            if -88.135 < r.lon < -88.065 and 30.225 < r.lat < 30.262:
                axes[1].annotate(r.locality.replace("Dauphin Island--", "")[:24], (r.lon, r.lat), fontsize=6.5,
                                 color=INK, xytext=(4, 3), textcoords="offset points")
        axes[0].legend(loc="lower left", fontsize=7.5, frameon=False, title="Called beach by", title_fontsize=8, markerscale=2.5)
        fig.suptitle("What each rule calls beach (dot size = winter checklists; grey line = mapped shoreline; "
                     "gold = mapped sand)", fontsize=9.5, color=INK)
        fig.tight_layout(); pdf.savefig(fig); plt.close(fig)

        # ---------------------------------------------------------------- 3. yearly index per rule
        aw = ann[ann["season"] == "winter"]
        rules = list(COL)
        fig, axes = plt.subplots(4, 2, figsize=PAGE, sharex=True, sharey=True)
        ref = aw[aw["rule"] == "keyword (default)"]
        for ax, rule in zip(axes.ravel(), rules):
            a = aw[aw["rule"] == rule]
            if a.empty:
                ax.axis("off"); continue
            ax.plot(ref["season_year"], ref["index_rel"], color="#c2c2c2", lw=1.5, label="keyword (default)")
            ax.fill_between(a["season_year"], a["rel_lo"], a["rel_hi"], color=COL[rule], alpha=0.18, lw=0)
            ax.plot(a["season_year"], a["index_rel"], color=COL[rule], marker="o", ms=4)
            b = np.polyfit(a["season_year"], np.log(a["index_rel"]), 1)
            ax.plot(a["season_year"], np.exp(np.polyval(b, a["season_year"])), color=INK, lw=1, ls="--")
            r = w(rule)
            ax.set_title(f"{rule}: {fmt(r)}", fontsize=8.5, loc="left")
            ax.set_yscale("log"); ax.axhline(1, color="#c2c2c2", lw=0.6)
            ax.set_yticks([0.25, 0.5, 1, 2, 4], ["0.25", "0.5", "1", "2", "4"]); ax.minorticks_off()
            ax.set_xticks([2012, 2016, 2020, 2024])
        axes.ravel()[-1].axis("off")
        axes.ravel()[-1].text(0, 0.9, "\n".join(textwrap.wrap(
            "Each panel: the yearly index for a standard 1-hour beach checklist, scaled so its average is 1. "
            "Shaded = 95% band from 200 resamples of observers. Dashed = fitted trend line. Grey = the keyword rule, "
            "for comparison. Log scale, so equal steps are equal % changes. Gaps: winters with too few checklists.", 48)),
            fontsize=8, color=INK2, va="top", transform=axes.ravel()[-1].transAxes)
        fig.supxlabel("winter (year of January)", color=INK2); fig.supylabel("relative index (log scale)", color=INK2)
        fig.suptitle("Page 3. The yearly index under each beach rule, winter", fontsize=11, color=INK, x=0.08, ha="left")
        fig.tight_layout(); pdf.savefig(fig); plt.close(fig)

        # ---------------------------------------------------------------- 4. encounter vs count
        fig, axes = plt.subplots(2, 1, figsize=PAGE, sharex=True)
        for ax, col, ttl in [(axes[0], "enc", "Chance a standard checklist records any Sanderling"),
                             (axes[1], "cnt", "Expected number when Sanderlings are recorded")]:
            for rule, mk in zip(MAIN, "osD^"):
                a = aw[aw["rule"] == rule]
                ax.plot(a["season_year"], a[col], color=COL[rule], marker=mk, ms=5, label=rule)
                ax.annotate(rule, (a["season_year"].iloc[-1], a[col].iloc[-1]), xytext=(5, 0),
                            textcoords="offset points", fontsize=7.5, color=INK, va="center")
            ax.set_title(ttl, loc="left"); ax.set_xlim(None, aw["season_year"].max() + 3)
        axes[0].set_ylim(0, 1); axes[0].legend(frameon=False, fontsize=8, loc="lower left")
        axes[1].set_xlabel("winter (year of January)")
        fig.suptitle("Page 4. What drives the index: index = chance of any × number when seen", fontsize=11,
                     color=INK, x=0.08, ha="left")
        fig.text(0.08, 0.015, "\n".join(textwrap.wrap(
            "Model predictions for the same standard checklist every year (60 min, 1 km, one observer, 09:00, "
            "central beach). Under every rule the chance of any Sanderling changes little, while the number when "
            "seen falls by about two thirds. 'No beach filter' predicts for the central-beach zone, so it tracks the "
            "keyword rule closely. 'Shore 200 m' is lower because woods are mixed into its beach zones.", 120)),
            fontsize=8, color=INK2)
        fig.tight_layout(rect=(0, 0.05, 1, 0.97)); pdf.savefig(fig); plt.close(fig)

        # ---------------------------------------------------------------- 5. sample size and raw rate
        rw = raw[raw["season"] == "winter"]
        fig, axes = plt.subplots(2, 1, figsize=PAGE, sharex=True)
        for rule, mk in zip(MAIN, "osD^"):
            a = rw[rw["rule"] == rule]
            for ax, col in ((axes[0], "checklists"), (axes[1], "sanderling_rate")):
                ax.plot(a["season_year"], a[col], color=COL[rule], marker=mk, ms=5, label=rule)
                ax.annotate(rule, (a["season_year"].iloc[-1], a[col].iloc[-1]), xytext=(5, 0),
                            textcoords="offset points", fontsize=7.5, color=INK, va="center")
        axes[0].set_title("Winter checklists used by the model, per year", loc="left")
        axes[1].set_title("Raw share of those checklists with a Sanderling (no model)", loc="left")
        axes[1].set_ylim(0, 1); axes[1].set_xlim(None, rw["season_year"].max() + 3)
        axes[1].set_xlabel("winter (year of January)"); axes[0].legend(frameon=False, fontsize=8)
        fig.suptitle("Page 5. How much data each rule uses, and the raw Sanderling rate", fontsize=11, color=INK,
                     x=0.08, ha="left")
        fig.text(0.08, 0.015, "\n".join(textwrap.wrap(
            "Checklists rise sharply after 2017 under every rule. The early winters rest on few checklists, so they "
            "carry more uncertainty but equal weight in the trend line. The raw rate is not corrected for effort, "
            "time or observer; it is shown only as a check that the model is not inventing the pattern.", 120)),
            fontsize=8, color=INK2)
        fig.tight_layout(rect=(0, 0.05, 1, 0.97)); pdf.savefig(fig); plt.close(fig)

        # ---------------------------------------------------------------- 6. single-year influence + periods
        fig, axes = plt.subplots(2, 1, figsize=PAGE, gridspec_kw={"height_ratios": [1.3, 1]})
        ax = axes[0]
        druls = [r for r in MAIN if r in drops["rule"].unique()]
        years = sorted(int(y) for y in drops.loc[drops["dropped"] != "none", "dropped"].unique())
        for i, rule in enumerate(druls):
            d = drops[drops["rule"] == rule]
            base = float(d.loc[d["dropped"] == "none", "pct_per_year"].iloc[0])
            dd = d[d["dropped"] != "none"].assign(y=lambda x: x["dropped"].astype(int))
            ax.plot(dd["y"], dd["pct_per_year"], color=COL[rule], marker="osD^"[i], ms=5, label=f"{rule} (all years {base:+.1f})")
            ax.axhline(base, color=COL[rule], lw=0.8, ls=":")
        ax.axhline(0, color=INK, lw=0.8)
        ax.set(title="Trend when one winter is left out (x = the winter removed)", xlabel="winter left out",
               ylabel="% change per year")
        ax.legend(frameon=False, fontsize=8, loc="lower left")
        ax = axes[1]; ax.axis("off")
        rows = []
        for rule in rules:
            a = aw[aw["rule"] == rule]
            if a.empty:
                continue
            def t(sub):
                if len(sub) < 4:
                    return "-"
                return f"{100 * np.expm1(np.polyfit(sub['season_year'], np.log(sub['index']), 1)[0]):+.1f}"
            rows.append([rule, t(a[a["season_year"] <= 2019]), t(a[a["season_year"] >= 2019]),
                         t(a[a["season_year"] >= 2016]), t(a)])
        tab = ax.table(cellText=rows, colLabels=["rule", "2012-2019", "2019-2026", "2016-2026", "all winters"],
                       loc="upper center", cellLoc="center", colWidths=[0.34, 0.15, 0.15, 0.15, 0.15])
        tab.auto_set_font_size(False); tab.set_fontsize(8.5); tab.scale(1, 1.5)
        for (r_, c_), cell in tab.get_celld().items():
            cell.set_edgecolor(GRID)
            if r_ == 0:
                cell.set_text_props(weight="bold")
        ax.set_title("Trend (% per year) fitted over sub-periods of the same yearly index", loc="left")
        fig.suptitle("Page 6. Is the trend driven by particular winters?", fontsize=11, color=INK, x=0.08, ha="left")
        fig.text(0.08, 0.03, "\n".join(textwrap.wrap(
            "Left-out trends are the mean of 5 subsampling seeds without resampling observers. Sub-period trends "
            "are straight lines through the point estimates on page 3 (no intervals). Short periods are noisy.", 120)),
            fontsize=8, color=INK2)
        fig.tight_layout(rect=(0, 0.06, 1, 0.97)); pdf.savefig(fig); plt.close(fig)

        # ---------------------------------------------------------------- 7. forest plot
        fig, axes = plt.subplots(2, 1, figsize=(8.5, 8), sharex=True)
        for ax, season in zip(axes, ("winter", "fall")):
            s = tr[tr["season"] == season].set_index("rule").reindex(rules)
            y = np.arange(len(s))
            for i, (rule, r) in enumerate(s.iterrows()):
                ax.plot([r.ci_lo, r.ci_hi], [i, i], color=COL[rule], lw=2.5, solid_capstyle="round")
                ax.plot(r.pct_per_year, i, "o", color=COL[rule], ms=8, markeredgecolor="white", markeredgewidth=1.5)
                ax.text(3, i, f"{r.pct_per_year:+.1f}%   {int(r.checklists)} checklists, {int(r.years_fitted)} winters",
                        va="center", fontsize=7.5, color=INK2)
            ax.axvline(0, color=INK, lw=0.8)
            ax.set_yticks(y, rules); ax.invert_yaxis(); ax.grid(axis="y", visible=False)
            ax.set_title(f"Dauphin Island, {season}" + (" (headline)" if season == "winter" else " (no tide term)"),
                         loc="left")
            ax.set_xlim(-18, 14); ax.set_xticks([-15, -10, -5, 0])
        axes[1].set_xlabel("% change per year (dot = estimate, bar = 95% interval)")
        fig.suptitle("Page 7. Trend under each rule", fontsize=11, color=INK, x=0.08, ha="left")
        fig.tight_layout(); pdf.savefig(fig); plt.close(fig)

        # ---------------------------------------------------------------- 8. recommendation
        agree = w("all rules agree")
        text_page(pdf, "Recommendation: how to make the beach labels accurate", [
            ("h", "What matters most"),
            ("p", f"Under the keyword rule, {hot.at_hotspots:.0%} of winter beach checklists come from "
                  f"{int(hot.hotspots_used)} shared hotspots. Personal locations ({int(hot.personal_locations_used)} of "
                  "them) supply the rest. Getting those few hotspots right is most of the job. A hotspot's pin is "
                  "often in its parking lot (the Pier pin is 75 m from the shoreline), so judging the pin alone "
                  "misjudges it."),
            ("h", "Recommended procedure (outcome-blind)"),
            ("b", "1. Write the definition first: a checklist is beach if the birder would be looking at open sand "
                  "or shell beach at the water's edge."),
            ("b", "2. Hotspots: list every hotspot with 20 or more winter checklists. Label each one by hand from "
                  "satellite imagery and the eBird hotspot page, without looking at its Sanderling numbers. That is "
                  "about 25 decisions. Two of you label separately, then settle any disagreements."),
            ("b", "3. Personal locations: label with a polygon you draw around the sand beaches (Gulf front, west-end "
                  "spit, Pelican Island and Pelican Point), extending about 100 m inland to catch parking and "
                  "walkways. Start from the mapped sand layer and correct it, rather than drawing from scratch."),
            ("b", "4. Ambiguous hotspots (island-wide 'Dauphin Island', the golf club, Fort Gaines): decide once, "
                  "write the reason down, and report the trend with them in and out."),
            ("b", "5. Score the result against the blind 120-location sample (beach_rules_comparison.ipynb, step 6) and report the "
                  "agreement."),
            ("h", "Is a polygon better than the current rules?"),
            ("p", "Yes for personal locations, compared with the keyword rule: personal locations named by street address carry no "
                  "habitat information, and a polygon is blind to Sanderling data. But a polygon alone repeats the "
                  "pin problem for hotspots, so combine it with step 2. Do not use the island outline you drew "
                  "earlier for this: it marks the study area, not the beach."),
            ("h", "What to report until then"),
            ("p", f"Keep the keyword rule as the headline ({fmt(kw)}). Report the range across rules as a "
                  f"sensitivity: mapped sand {sand.pct_per_year:+.1f}, all rules agree {agree.pct_per_year:+.1f}, "
                  f"shoreline 200 m {s200.pct_per_year:+.1f}, no filter {nof.pct_per_year:+.1f}. Say that rules "
                  "taking in woodland give smaller declines. Do not pick the rule with the most striking trend; "
                  "pick by the hand-label score."),
            ("h", "Limits that remain"),
            ("b", "A traveling checklist can cover up to 5 km, but it has one pin."),
            ("b", "Beaches change: Pelican Island's shape has shifted since 2010, but labels are fixed for all years."),
            ("b", "The intervals do not include uncertainty about the labels."),
        ])
    print("written", OUT)


if __name__ == "__main__":
    main()
