"""Helpers for beach_rules_comparison.ipynb: label every location under each beach rule, inspect the labels, and score them
against blind hand labels once those exist.

Rules (a location is 'beach' when its pin is ...):
    keyword        named with one of the hand-picked words (notebook 01 / ontario_process.sites)
    shore 100/200/400 m   within that distance of the mapped open-water shoreline (OpenStreetMap)
    sand 200 m     within 200 m of a mapped beach, sand or shoal area (OpenStreetMap)
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import _paths  # noqa: F401  (must come first: finds src/ and redirects outputs)
import sanderling_pipeline as sp
import shoreline_habitat as sh
from ontario_process import analysis as an

RULES = {"keyword": None, "shore 100 m": ("shore", 100), "shore 200 m": ("shore", 200),
         "shore 400 m": ("shore", 400), "sand 200 m": ("sand", 200)}
VERIFY_DIR = sp.DATA_DIR / "verification"


# ----------------------------------------------------------------------------------------------
# Labels
# ----------------------------------------------------------------------------------------------
def beach_mask(loc: pd.DataFrame, rule: str) -> pd.Series:
    """True/False 'is beach' for each location under a rule."""
    if RULES[rule] is None:
        return loc["habitat_class"] == "beach"
    layer, metres = RULES[rule]
    return loc[f"{layer}_m"] <= metres


def relabelled(name: str, df: pd.DataFrame, loc: pd.DataFrame, beach) -> pd.DataFrame:
    """Checklist table with habitat_class and zone set from a True/False column over `loc`."""
    return sh.relabel(df, sh.labels_from_mask(name, loc, beach))


def rule_sizes(name: str, df: pd.DataFrame, loc: pd.DataFrame) -> pd.DataFrame:
    """How many locations and checklists (all seasons) each rule calls beach, and how many of those
    the keyword rule also calls beach."""
    n = df["locality_id"].value_counts()
    kw = beach_mask(loc, "keyword")
    rows = []
    for rule in RULES:
        m = beach_mask(loc, rule)
        rows.append({"rule": rule, "locations": int(m.sum()),
                     "checklists": int(n.reindex(loc.loc[m, "locality_id"]).sum()),
                     "also_keyword": int(n.reindex(loc.loc[m & kw, "locality_id"]).sum())})
    return pd.DataFrame(rows)


def busiest_table(df: pd.DataFrame, loc: pd.DataFrame, season: str, top: int = 15) -> pd.DataFrame:
    """The busiest locations in a season, with each rule's answer. The Sanderling rate is shown only
    to spot obvious mistakes; it is not used to choose or tune any rule."""
    s = df[df["season"] == season]
    g = s.groupby("locality_id").agg(checklists=("detected", "size"), sanderling_rate=("detected", "mean"))
    t = loc.set_index("locality_id").join(g, how="inner").nlargest(top, "checklists")
    out = t[["locality", "checklists", "sanderling_rate", "shore_m", "sand_m"]].copy()
    # personal locations are often named by street address: never print those names
    kind = df.groupby("locality_id")["locality_type"].first().reindex(t.index)
    out.loc[kind.eq("P").to_numpy(), "locality"] = "(personal location)"
    out["locality"] = out["locality"].str.replace(r"^(Dauphin Island|Presqu'ile Provincial Park|Rondeau PP)--", "",
                                                  regex=True).str[:45]
    for rule in RULES:
        out[rule] = np.where(beach_mask(t, rule), "beach", "·")
    return out.round({"sanderling_rate": 2, "shore_m": 0, "sand_m": 0}).reset_index(drop=True)


# ----------------------------------------------------------------------------------------------
# Trends
# ----------------------------------------------------------------------------------------------
def fit(df: pd.DataFrame, season: str, B: int, extra: dict | None = None) -> dict:
    """run_site plus the spread of the point estimate over 10 subsampling seeds (the noise floor:
    differences smaller than this are not differences between rules)."""
    info, _ = an.run_site(df, season, B=B)
    if not info.get("note", "").startswith("fewer than 4") and "model" not in info.get("note", ""):
        d = an._prepared(df, season, "beach")
        seeds = [sp.run_draws(d, an.SPEC, B=0, seed=s, progress=False)[1] for s in range(1, 11)]
        v = [t["pct_per_year"].iloc[0] for t in seeds if len(t)]
        info.update(seed_lo=min(v), seed_hi=max(v))
        info["sanderling_rate"] = float(d["detected"].mean())
    return {**(extra or {}), **info}


# ----------------------------------------------------------------------------------------------
# Hand labels (blind verification sample from make_verification_sample.py)
# ----------------------------------------------------------------------------------------------
def labelled_files() -> list:
    """Every reviewer file in data/verification/ that has at least one label filled in."""
    out = []
    for p in sorted(VERIFY_DIR.glob("*.geojson")):
        feats = json.loads(p.read_text())["features"]
        if any(str(f["properties"].get("label", "")).strip() for f in feats):
            out.append(p)
    return out


def read_labels(path) -> pd.DataFrame:
    feats = json.loads(path.read_text())["features"]
    lab = pd.DataFrame([{"id": f["properties"]["id"], "label": str(f["properties"].get("label", "")).strip().lower()}
                        for f in feats])
    lab["label"] = lab["label"].replace({"no": "not", "not beach": "not", "yes": "beach", "?": "unsure"})
    return lab


def sample_weights(key: pd.DataFrame) -> pd.Series:
    """How many locations each sampled location stands for. Within each rule-answer group the busiest
    picks are taken with certainty (weight 1); the random picks stand for the rest of the group."""
    rules = ["keyword_beach", "shore_beach", "sand_beach"]
    w = pd.Series(1.0, index=key.index)
    for _, g in key.groupby(rules):
        rand = g[g["picked_as"] == "random"]
        if len(rand):
            busiest = (g["picked_as"] == "busiest").sum()
            w[rand.index] = (g["group_size"].iloc[0] - busiest) / len(rand)
    return w


def score_rules(path) -> pd.DataFrame:
    """For one reviewer: how well each rule matches the hand labels, weighted to stand for all
    Dauphin locations, and also weighted by checklists (what matters for the trend)."""
    key = pd.read_csv(VERIFY_DIR / "dauphin_key.csv")
    key["w_loc"] = sample_weights(key)
    key["w_chk"] = key["w_loc"] * key["n_checklists"]
    d = key.merge(read_labels(path), on="id")
    sure = d[d["label"].isin(["beach", "not"])]
    truth = sure["label"] == "beach"
    rows = []
    for rule, col in [("keyword", "keyword_beach"), ("shore 200 m", "shore_beach"), ("sand 200 m", "sand_beach")]:
        said = sure[col].astype(bool)
        for weight in ("w_loc", "w_chk"):
            w = sure[weight]
            rows.append({"reviewer_file": path.name, "rule": rule,
                         "weighted_by": "locations" if weight == "w_loc" else "checklists",
                         "agreement": (w * (said == truth)).sum() / w.sum(),
                         "real_beach_caught": (w * (said & truth)).sum() / (w * truth).sum(),
                         "called_beach_is_beach": (w * (said & truth)).sum() / max((w * said).sum(), 1e-9)})
    out = pd.DataFrame(rows)
    out["labelled"] = len(sure)
    out["unsure_or_blank"] = len(d) - len(sure)
    return out


def reviewer_agreement(paths) -> float | None:
    if len(paths) < 2:
        return None
    a, b = (read_labels(p).set_index("id")["label"] for p in paths[:2])
    both = a.index[(a != "") & (b.reindex(a.index).fillna("") != "")]
    return float((a[both] == b[both]).mean())
