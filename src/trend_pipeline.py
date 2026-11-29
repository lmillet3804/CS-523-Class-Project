"""Shared engine for the eBird trend pipeline at Dauphin Island, AL. Species-neutral: what differs between
species lives in a profile (species_profiles.py), and `load_species` gives one species' zero-filled table.

Used by the notebooks in this folder:

    01_build_database.ipynb           raw eBird -> checklists + detections (one DuckDB for every species)
    02_trend_pipeline.ipynb           the full pipeline: subsample + hurdle model -> annual index
    03_bias_adjustment_steps.ipynb    naive analysis, then add one bias correction at a time
    04_validation.ipynb               compare against independent reference sources
    05_northern_comparison.ipynb      the same pipeline at Ontario sites

Notebooks 02-05 read the species from the SPECIES environment variable (default sanderling);
run_species.py runs them for each profile. Everything that is a tunable choice (filters, strata,
model terms) is an argument here, so the notebooks can vary it.
"""
from __future__ import annotations

import gc
import json
import os
import warnings
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _path(name: str, default) -> Path:
    p = Path(os.getenv(name) or default)
    return p if p.is_absolute() else ROOT / p


DATA_DIR = _path("DATA_DIR", "data")
DB = _path("TREND_DB", DATA_DIR / "dauphin_island.duckdb")    # written by notebook 01
SAND_DB = DB                                                  # old name, kept for old scripts
RESULTS_ROOT = _path("RESULTS_DIR", "results")
RESULTS_DIR = RESULTS_ROOT / "sanderling"                     # set per species by use_species()
REFERENCE_DIR = Path(__file__).resolve().parent / "reference"

NOAA_STATION = "8735180"          # Dauphin Island, AL (verify at tidesandcurrents.noaa.gov)

# months of each season window, and the month the season starts in (winter starts the Dec before)
SEASON_MONTHS = {"winter": (12, 1, 2), "fall": (8, 9, 10), "spring": (3, 4, 5)}


# ----------------------------------------------------------------------------------------------
# Tide (NOAA CO-OPS)
# ----------------------------------------------------------------------------------------------
def fetch_noaa_tide(years, station: str = NOAA_STATION, cache: Path | None = None) -> pd.DataFrame:
    """Hourly water level (m, MLLW, local standard/daylight time) from NOAA, cached as CSV.

    Returns columns [ts, tide_m]. Years that fail to download are skipped with a warning.
    """
    import urllib.request

    cache = Path(cache) if cache else DATA_DIR / f"noaa_{station}_hourly.csv"
    have = pd.read_csv(cache, parse_dates=["ts"]) if cache.exists() else pd.DataFrame(columns=["ts", "tide_m"])
    have_years = set(have["ts"].dt.year) if len(have) else set()
    frames = [have] if len(have) else []
    for y in sorted(set(int(v) for v in years) - have_years):
        url = ("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=hourly_height"
               f"&application=ebird_class_project&begin_date={y}0101&end_date={y}1231&datum=MLLW"
               f"&station={station}&time_zone=lst_ldt&units=metric&format=csv")
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                raw = pd.read_csv(r)
            raw.columns = [c.strip() for c in raw.columns]
            if "Water Level" not in raw.columns:
                raise ValueError(raw.iloc[0, 0] if len(raw) else "empty response")
            frames.append(pd.DataFrame({"ts": pd.to_datetime(raw["Date Time"]),
                                        "tide_m": pd.to_numeric(raw["Water Level"], errors="coerce")}))
        except Exception as e:   # network down, gauge not reporting that year, ...
            warnings.warn(f"NOAA tide {y}: {e}")
    if not frames:
        return pd.DataFrame(columns=["ts", "tide_m"])
    out = pd.concat(frames).drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(cache, index=False)
    return out


# ----------------------------------------------------------------------------------------------
# Loading and filtering
# ----------------------------------------------------------------------------------------------
def load_table(name: str = "checklists", db: Path | str | None = None) -> pd.DataFrame:
    import duckdb
    con = duckdb.connect(str(db or DB), read_only=True)
    try:
        return con.execute(f"SELECT * FROM {name}").df()
    finally:
        con.close()


def species_sql(sci: str) -> str:
    """One species' zero-filled checklist table, from the `checklists` and `detections` tables.

    A checklist without the species is a zero. A checklist whose record of the species is unapproved
    is left out (it is neither a detection nor an absence); it still counts for every other species.
    'X' (present, not counted) is a detection with count NULL and x_count TRUE.
    """
    s = sci.replace("'", "''")
    return f"""
        SELECT c.*,
               CASE WHEN d.checklist_id IS NULL THEN 0 ELSE 1 END      AS detected,
               CASE WHEN d.checklist_id IS NULL THEN 0 ELSE d.count END AS count,
               COALESCE(d.count IS NULL AND d.checklist_id IS NOT NULL, FALSE) AS x_count,
               COALESCE(d.reviewed, FALSE)  AS sp_reviewed,
               COALESCE(d.has_media, FALSE) AS sp_has_media
        FROM checklists c
        LEFT JOIN (SELECT * FROM detections WHERE species = '{s}') d USING (checklist_id)
        WHERE NOT COALESCE(d.unapproved, FALSE)"""


def _profile(species):
    from species_profiles import get_profile
    return get_profile(species)


def load_species(species, db: Path | str | None = None) -> pd.DataFrame:
    """Checklists zero-filled for one species (a profile, its slug, or its scientific name)."""
    import duckdb
    sci = species if isinstance(species, str) and " " in species else _profile(species).sci
    with duckdb.connect(str(db or DB), read_only=True) as con:
        return con.execute(species_sql(sci)).df()


def load_records(species, db: Path | str | None = None) -> pd.DataFrame:
    """Every approved record of one species in the study box, any protocol, no filtering (notebook 03's N0)."""
    import duckdb
    sci = _profile(species).sci
    with duckdb.connect(str(db or DB), read_only=True) as con:
        return con.execute("SELECT * FROM records_all WHERE species = ?", [sci]).df()


def use_species(species):
    """Point RESULTS_DIR at results/<species>/ and return the species' profile."""
    global RESULTS_DIR
    p = _profile(species)
    RESULTS_DIR = RESULTS_ROOT / p.slug
    return p


@dataclass(frozen=True)
class Filters:
    """Which checklists enter an analysis. All fields are tunable per run."""
    season: str | None = "winter"          # 'winter' | 'fall' | 'spring' | None (all year)
    habitat: str | tuple | None = "beach"  # habitat_class(es) to keep, or None for all
    max_duration: float | None = 300       # minutes
    max_distance: float | None = 5         # km
    max_observers: int | None = 10
    protocols: tuple | None = ("P21", "P22")
    exclude_structured: bool = True        # drop ISS / Audubon Coastal Bird Survey checklists
    exclude_cbc_day: bool = True           # drop Christmas Bird Count days (validation hygiene)
    media_only: bool = False               # sensitivity: only checklists with media
    exclude_season_years: tuple = ()
    min_year: int | None = None
    max_year: int | None = None


def apply_filters(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    m = pd.Series(True, index=df.index)
    if f.season:
        m &= df["season"] == f.season
    if f.habitat:
        m &= df["habitat_class"].isin([f.habitat] if isinstance(f.habitat, str) else f.habitat)
    if f.max_duration is not None:
        m &= df["duration_min"] <= f.max_duration
    if f.max_distance is not None:
        m &= df["distance_km"] <= f.max_distance
    if f.max_observers is not None:
        m &= df["n_observers"] <= f.max_observers
    if f.protocols:
        m &= df["protocol"].isin(f.protocols)
    if f.exclude_structured:
        m &= ~(df["is_iss"] | df["is_acbs"])
    if f.exclude_cbc_day:
        m &= ~df["cbc_day"]
    if f.media_only:
        m &= df["any_media"]
    if f.exclude_season_years:
        m &= ~df["season_year"].isin(f.exclude_season_years)
    if f.min_year is not None:
        m &= df["season_year"] >= f.min_year
    if f.max_year is not None:
        m &= df["season_year"] <= f.max_year
    return df[m].copy()


def year_table(df: pd.DataFrame, season: str | None = None) -> pd.DataFrame:
    """Checklists, detections and observers per season_year; `full_season` is False when the
    season window is only partly covered (e.g. the current, unfinished winter)."""
    g = df.groupby("season_year")
    t = pd.DataFrame({
        "n_checklists": g.size(),
        "n_detections": g["detected"].sum(),
        "n_observers": g["observer_id"].nunique(),
        "months_present": g["month"].nunique(),
    })
    t["encounter_rate"] = t["n_detections"] / t["n_checklists"]
    t["x_share_of_detections"] = g.apply(lambda x: x.loc[x["detected"] == 1, "x_count"].mean(),
                                         include_groups=False)
    if season in SEASON_MONTHS:
        t["full_season"] = t["months_present"] >= len(SEASON_MONTHS[season])
    return t.reset_index()


def keep_estimable_years(df: pd.DataFrame, min_checklists: int = 50, season: str | None = None,
                         require_full_season: bool = True):
    """Drop season-years with too few checklists (or a partly-covered season window)."""
    t = year_table(df, season)
    ok = t["n_checklists"] >= min_checklists
    if require_full_season and "full_season" in t:
        ok &= t["full_season"]
    return df[df["season_year"].isin(t.loc[ok, "season_year"])].copy(), t.assign(kept=ok)


# ----------------------------------------------------------------------------------------------
# Subsampling
# ----------------------------------------------------------------------------------------------
def add_duration_bin(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["dur_bin"] = pd.cut(df["duration_min"], [0, 30, 60, 120, np.inf],
                           labels=["<30", "30-60", "60-120", "120+"], right=False).astype(str)
    return df


def stratified_subsample(df: pd.DataFrame, rng: np.random.Generator, k: int = 2,
                         strata=("zone", "week", "season_year", "dur_bin")) -> pd.DataFrame:
    """Keep at most k detections + k non-detections per stratum (case-controlled sampling).

    Caps rather than equalises: thin strata keep everything they have, so recent data is not
    thrown away to match the thinnest year.
    """
    keys = list(strata) + ["detected"]
    shuffled = df.iloc[rng.permutation(len(df))]
    return shuffled.groupby(keys, sort=False, observed=True).head(k)


def resample_observers(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Cluster (block) bootstrap: draw observers with replacement and take all their checklists."""
    obs = df["observer_id"].unique()
    pick = rng.choice(obs, size=len(obs), replace=True)
    mult = pd.Series(pick).value_counts()
    sub = df[df["observer_id"].isin(mult.index)]
    return sub.loc[sub.index.repeat(sub["observer_id"].map(mult).to_numpy())]


# ----------------------------------------------------------------------------------------------
# Model
# ----------------------------------------------------------------------------------------------
# Each model-term group: (formula piece, source column(s) that must vary for it to be identifiable)
TERMS = {
    "effort":  [("np.log(duration_min)", "duration_min"), ("I(np.log(duration_min)**2)", "duration_min"),
                ("np.log1p(distance_km)", "distance_km"), ("np.log(n_observers)", "n_observers"),
                ("C(protocol)", "protocol")],
    "season":  [("season_day", "season_day"), ("I(season_day**2)", "season_day")],
    "habitat": [("C(zone)", "zone")],
    "detect":  [("start_hour", "start_hour"), ("I(start_hour**2)", "start_hour"),
                ("is_weekend", "is_weekend")],
    "tide":    [("tide_m", "tide_m"), ("I(tide_m**2)", "tide_m")],
    "skill":   [("observer_skill_z", "observer_skill_z")],
}
TERM_COLUMNS = {"effort": ["duration_min", "distance_km", "n_observers", "protocol"],
                "season": ["season_day"], "habitat": ["zone"],
                "detect": ["start_hour", "is_weekend"], "tide": ["tide_m"], "skill": ["observer_skill_z"]}
ALL_TERMS = ("effort", "season", "habitat", "detect", "tide", "skill")


@dataclass(frozen=True)
class Spec:
    """One model configuration. `terms` are names from TERMS; the year term is always included.
    `std_zone` is the zone of the standard checklist (the busiest zone if the data has no such zone)."""
    name: str = "full"
    terms: tuple = ALL_TERMS
    k: int | None = 2                       # cap per stratum; None = no subsampling
    strata: tuple = ("zone", "week", "season_year", "dur_bin")
    observer_boot: bool = True
    std_zone: str | None = "central_beach"


def prepare(df: pd.DataFrame, need_terms=ALL_TERMS) -> pd.DataFrame:
    """Add derived columns and drop rows missing any covariate the listed term groups need.

    Observer skill: missing (observers with few other checklists) is set to the median, then
    z-scored. Tide: with the tide term, rows without a tide reading are dropped.
    """
    df = add_duration_bin(df)
    df["is_weekend"] = df["is_weekend"].astype(int)
    sk = df["observer_skill"]
    sk = sk.fillna(sk.median())
    sd = sk.std()
    df["observer_skill_z"] = (sk - sk.mean()) / (sd if sd and sd > 0 else 1.0)
    cols = [c for t in need_terms for c in TERM_COLUMNS[t]]
    return df.dropna(subset=cols).copy()


def _rhs(d: pd.DataFrame, terms) -> str:
    parts = []
    for t in terms:
        for piece, col in TERMS[t]:
            if d[col].nunique() > 1:
                parts.append(piece)
    return " + ".join(["C(season_year)"] + parts)


def standard_checklist(d: pd.DataFrame, years, zone: str | None = "central_beach") -> pd.DataFrame:
    """The fixed checklist every year is predicted for (design doc: 60 min Traveling, 1 km,
    1 observer, median skill, the profile's zone, mid-tide, 09:00, weekday, middle of the window)."""
    zones = d["zone"].value_counts()
    zone = zone if zone in zones.index else zones.index[0]
    protocols = d["protocol"].value_counts()
    protocol = "P22" if "P22" in protocols.index else protocols.index[0]
    base = dict(duration_min=60.0, distance_km=1.0, n_observers=1, protocol=protocol, zone=zone,
                season_day=float(d["season_day"].median()), start_hour=9.0, is_weekend=0,
                tide_m=float(d["tide_m"].median()) if d["tide_m"].notna().any() else 0.0,
                observer_skill_z=0.0)
    return pd.DataFrame([{**base, "season_year": int(y)} for y in years])


def fit_year_index(d: pd.DataFrame, terms, std_zone: str | None = "central_beach") -> pd.DataFrame | None:
    """Two-part (hurdle) model -> annual relative-abundance index for the standard checklist.

    encounter: logistic GLM on all checklists;  count: negative-binomial GLM on detections with
    a numeric count ('X' detections are in the first part only);  index = encounter x count.
    The count model's alpha is a moment estimate; when huge flocks make that fit diverge, the count
    model is fitted by maximum likelihood instead (alpha estimated jointly).
    Returns columns [season_year, enc, cnt, index], or None if the fit is not possible.
    """
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    pos = d[(d["detected"] == 1) & (d["count"] > 0)]
    # a year needs a few checklists and a few countable detections to get its own level
    n_all, n_pos = d["season_year"].value_counts(), pos["season_year"].value_counts()
    years = sorted(y for y in n_all.index if n_all[y] >= 10 and n_pos.get(y, 0) >= 3)
    if len(years) < 4:
        return None
    d, pos = d[d["season_year"].isin(years)], pos[pos["season_year"].isin(years)]
    rhs = _rhs(d, terms)
    std = standard_checklist(d, years, std_zone)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            enc = smf.glm("detected ~ " + rhs, d, family=sm.families.Binomial()).fit()
            # NB dispersion from a Poisson fit (Cameron-Trivedi moment estimate), then NB GLM
            pois = smf.glm("count ~ " + rhs, pos, family=sm.families.Poisson()).fit()
            mu = pois.fittedvalues
            alpha = float(np.clip((((pos["count"] - mu) ** 2 - mu) / mu**2).sum() / max(len(pos) - pois.df_model - 1, 1),
                                  0.01, 50))
            nb = smf.glm("count ~ " + rhs, pos, family=sm.families.NegativeBinomial(alpha=alpha))
            try:
                cnt = nb.fit()
            except ValueError:
                # A few huge flocks (e.g. 10,000 cormorants) inflate the moment estimate of alpha until the fit
                # diverges. Only then: fit the negative binomial by maximum likelihood (alpha estimated with
                # the coefficients, Newton's method started from the Poisson fit) and predict from that.
                cnt = smf.negativebinomial("count ~ " + rhs, pos).fit(
                    start_params=np.append(pois.params.values, 1.0), method="newton", maxiter=200, disp=0)
                if not cnt.mle_retvals.get("converged", False):
                    raise
            out = pd.DataFrame({"season_year": years,
                                "enc": np.asarray(enc.predict(std)),
                                "cnt": np.asarray(cnt.predict(std))})
        except Exception:
            return None
        finally:
            # patsy/statsmodels fits create reference cycles that Python frees only occasionally;
            # in a loop of hundreds of fits that leaked ~12 MB per fit (see analysis.ipynb).
            gc.collect()
    out["index"] = out["enc"] * out["cnt"]
    return out


def simple_index(df: pd.DataFrame, kind: str) -> pd.DataFrame | None:
    """Model-free annual index. kind: 'sum' (total reported count), 'mean' (mean count per checklist,
    'X' detections dropped), 'enc' (share of checklists with the species)."""
    g = df.groupby("season_year")
    if kind == "sum":
        s = g["count"].sum()
    elif kind == "mean":
        s = df.dropna(subset=["count"]).groupby("season_year")["count"].mean()
    elif kind == "enc":
        s = g["detected"].mean()
    else:
        raise ValueError(kind)
    s = s[s > 0]
    return pd.DataFrame({"season_year": s.index, "index": s.values}) if len(s) >= 4 else None


def trend_from_index(idx: pd.DataFrame) -> float:
    """% change per year: exp(slope of log(index) on year) - 1."""
    b = np.polyfit(idx["season_year"].to_numpy(float), np.log(idx["index"].to_numpy(float)), 1)[0]
    return float(np.expm1(b))


def _one_draw(df: pd.DataFrame, spec: Spec | None, kind: str | None, rng, k_override=None):
    d = resample_observers(df, rng) if (spec is None or spec.observer_boot) else df
    if spec is not None and (k_override or spec.k):
        d = stratified_subsample(d, rng, k_override or spec.k, spec.strata)
    if spec is not None:
        return fit_year_index(d, spec.terms, spec.std_zone)
    return simple_index(d, kind)


def run_draws(df: pd.DataFrame, spec: Spec | None = None, *, kind: str | None = None, B: int = 100,
              seed: int = 1, progress: bool = True):
    """Repeat resample -> (subsample) -> fit B times.

    Pass `spec` for the hurdle model or `kind` ('sum'/'mean'/'enc') for a model-free index.
    The first draw (draw=0) is the point estimate: full data, no resampling.
    Returns (index_draws, trend_draws, n_failed).
    """
    # Random draws pick rows by position, so fix the order: otherwise the same seed gives a different answer
    # whenever the database returns rows in a different order.
    if "checklist_id" in df:
        df = df.sort_values("checklist_id", kind="stable").reset_index(drop=True)
    idx_rows, trend_rows, failed = [], [], 0
    for b in range(B + 1):
        rng = np.random.default_rng([seed, b])
        if b == 0:   # point estimate on the full data (still subsampled if the spec asks for it)
            d = df
            if spec is not None and spec.k:
                d = stratified_subsample(d, rng, spec.k, spec.strata)
            idx = fit_year_index(d, spec.terms, spec.std_zone) if spec is not None else simple_index(d, kind)
        else:
            idx = _one_draw(df, spec, kind, rng)
        if idx is None or (idx["index"] <= 0).any():
            failed += b > 0
            continue
        idx = idx.assign(draw=b)
        idx_rows.append(idx)
        trend_rows.append({"draw": b, "pct_per_year": 100 * trend_from_index(idx)})
        if progress and b and b % 25 == 0:
            print(f"  draw {b}/{B}", flush=True)
    if not idx_rows:
        return pd.DataFrame(), pd.DataFrame(), failed
    return pd.concat(idx_rows, ignore_index=True), pd.DataFrame(trend_rows), failed


def summarize(index_draws: pd.DataFrame, trend_draws: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Annual index with percentile bands + one-line trend summary.

    `index_rel` rescales each draw by its own geometric mean over years, so shapes can be compared
    across methods whose absolute scales differ (counts per checklist vs total birds).
    """
    if index_draws.empty:
        return pd.DataFrame(), {}
    d = index_draws.copy()
    d["index_rel"] = d["index"] / d.groupby("draw")["index"].transform(lambda s: np.exp(np.log(s).mean()))
    pt, boot = d[d["draw"] == 0], d[d["draw"] > 0]
    src = boot if len(boot) else pt
    ann = src.groupby("season_year").agg(
        index_lo=("index", lambda s: s.quantile(0.025)), index_hi=("index", lambda s: s.quantile(0.975)),
        rel_lo=("index_rel", lambda s: s.quantile(0.025)), rel_hi=("index_rel", lambda s: s.quantile(0.975)),
        rel_median=("index_rel", "median"))
    ann = ann.join(pt.set_index("season_year")[["enc", "cnt", "index", "index_rel"]] if "enc" in pt else
                   pt.set_index("season_year")[["index", "index_rel"]]).reset_index()
    t_pt = trend_draws.loc[trend_draws["draw"] == 0, "pct_per_year"]
    t_b = trend_draws.loc[trend_draws["draw"] > 0, "pct_per_year"]
    src_t = t_b if len(t_b) else trend_draws["pct_per_year"]
    summ = {"pct_per_year": float(t_pt.iloc[0]) if len(t_pt) else float(src_t.median()),
            "pct_median": float(src_t.median()),
            "ci_lo": float(src_t.quantile(0.025)), "ci_hi": float(src_t.quantile(0.975)),
            "share_negative": float((src_t < 0).mean()), "n_draws": int(len(t_b)),
            "point_is_median": not len(t_pt)}     # True when the full-data fit (draw 0) failed
    return ann, summ


# ----------------------------------------------------------------------------------------------
# Comparison with reference series (notebook 04)
# ----------------------------------------------------------------------------------------------
def ols_trend(years, values) -> dict:
    """% per year with a 95% t-interval from a log-linear regression of an annual index."""
    from scipy import stats
    y, v = np.asarray(years, float), np.asarray(values, float)
    ok = np.isfinite(v) & (v > 0)
    y, lv = y[ok], np.log(v[ok])
    if len(y) < 4:
        return {"pct_per_year": np.nan, "ci_lo": np.nan, "ci_hi": np.nan, "n_years": int(len(y))}
    r = stats.linregress(y, lv)
    t = stats.t.ppf(0.975, len(y) - 2)
    return {"pct_per_year": 100 * np.expm1(r.slope),
            "ci_lo": 100 * np.expm1(r.slope - t * r.stderr), "ci_hi": 100 * np.expm1(r.slope + t * r.stderr),
            "n_years": int(len(y))}


def detrended_correlation(years_a, vals_a, years_b, vals_b) -> tuple[float, int]:
    """Correlation of log-index residuals after removing each series' own linear trend."""
    a = pd.Series(np.log(np.asarray(vals_a, float)), index=np.asarray(years_a)).dropna()
    b = pd.Series(np.log(np.asarray(vals_b, float)), index=np.asarray(years_b)).dropna()
    both = a.index.intersection(b.index)
    if len(both) < 5:
        return np.nan, int(len(both))
    res = []
    for s in (a[both], b[both]):
        x = s.index.to_numpy(float)
        res.append(s.to_numpy() - np.polyval(np.polyfit(x, s.to_numpy(), 1), x))
    return float(np.corrcoef(res[0], res[1])[0, 1]), int(len(both))


def compare_trends(pipe: dict, ref: dict) -> dict:
    """Margin-of-error metrics for one pipeline-vs-reference pair (each: pct_per_year, ci_lo, ci_hi)."""
    p, r = pipe["pct_per_year"], ref["pct_per_year"]
    return {
        "pipeline_pct": p, "reference_pct": r,
        "same_direction": bool(np.sign(p) == np.sign(r)) if np.isfinite(r) else None,
        "diff_pct_points": p - r if np.isfinite(r) else None,
        "intervals_overlap": bool(max(pipe["ci_lo"], ref["ci_lo"]) <= min(pipe["ci_hi"], ref["ci_hi"]))
        if np.isfinite(ref.get("ci_lo", np.nan)) and np.isfinite(ref.get("ci_hi", np.nan)) else None,
    }


# ----------------------------------------------------------------------------------------------
# Output helpers
# ----------------------------------------------------------------------------------------------
def save_csv(df: pd.DataFrame, name: str, subdir: str | None = None) -> Path:
    out = RESULTS_DIR / subdir if subdir else RESULTS_DIR
    out.mkdir(parents=True, exist_ok=True)
    path = out / name
    df.to_csv(path, index=False)
    return path


def save_json(obj: dict, name: str) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / name
    path.write_text(json.dumps(obj, indent=2, default=str))
    return path


def spec_dict(spec: Spec, filters: Filters) -> dict:
    return {"spec": asdict(spec), "filters": asdict(filters)}


# ----------------------------------------------------------------------------------------------
# Audubon CBC Trend Viewer download (modelled regional indices; notebook 04)
# ----------------------------------------------------------------------------------------------
def _tv_files(species: str, cache_dir: Path) -> tuple[Path, Path]:
    slug = species.lower().replace(" ", "_").replace("-", "_")
    return (cache_dir / f"cbc_trend_viewer_{slug}_indices.csv", cache_dir / f"cbc_trend_viewer_{slug}_trends.csv")


def load_cbc_trend_viewer(zip_path: str | os.PathLike | None, species: str = "Sanderling",
                          cache_dir: Path | None = None):
    """One species' rows (by common name) of Audubon's CBC Trend Viewer download ("US and Canada Trends.zip").

    The two source CSVs are ~240 MB and not UTF-8, so on the first call the rows of every candidate species
    are extracted in one pass and cached per species under DATA_DIR. Returns (indices, trends) DataFrames
    (empty if the species is not in the download), or (None, None) if no zip/cache is available.
    Indices: region, count_number, year_start, year_end, annual_index, index_lcl, index_ucl
    (the winter's `season_year` is `year_end`). Trends: region, trend_type, year_start, year_end,
    annual_percent_change, annual_change_lcl, annual_change_ucl, ...
    """
    import zipfile
    from species_profiles import CANDIDATES
    cache_dir = Path(cache_dir) if cache_dir else DATA_DIR
    f_idx, f_tr = _tv_files(species, cache_dir)
    if not (f_idx.exists() and f_tr.exists()):
        if not zip_path or not Path(zip_path).exists():
            return None, None
        cache_dir.mkdir(parents=True, exist_ok=True)
        names = sorted({species, *(c for c, _ in CANDIDATES)})
        with zipfile.ZipFile(zip_path) as z:
            for key, pos in (("cbc_indices", 0), ("cbc_trends", 1)):
                name = next(n for n in z.namelist() if key in n and n.endswith(".csv"))
                with z.open(name) as fh:
                    rows = pd.concat(c[c["common_name"].isin(names)]
                                     for c in pd.read_csv(fh, encoding="latin-1", chunksize=500_000))
                for n in names:
                    rows[rows["common_name"] == n].to_csv(_tv_files(n, cache_dir)[pos], index=False)
    return pd.read_csv(f_idx), pd.read_csv(f_tr)
