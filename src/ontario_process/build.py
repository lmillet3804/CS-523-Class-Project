"""Turn a converted eBird DuckDB (table `ebd`) plus its sampling file into one row per checklist.

Same steps, in the same order, as 01_build_database.ipynb: tables checklists (no species columns) and
detections (one row per checklist and candidate species seen). Differences for northern sites:
no tide (tide_m = 0, so the model drops the term) and no Christmas Bird Count days.
`compare_with_notebook01` checks that this code reproduces notebook 01 on the Dauphin Island data.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

import trend_pipeline as sp

from species_profiles import CANDIDATE_SCI

from .sites import Site, classify_localities

OUT_DIR = sp.DATA_DIR / "northern"
YEAR_MIN = 2003

_q = lambda p: str(p).replace("'", "''")


def _where(site: Site) -> str:
    project = f""" AND "PROJECT NAMES" LIKE '%{_q(site.project)}%'""" if site.project else ""
    return (f'TRY_CAST("LATITUDE" AS DOUBLE) BETWEEN {site.lat[0]} AND {site.lat[1]} '
            f'AND TRY_CAST("LONGITUDE" AS DOUBLE) BETWEEN {site.lon[0]} AND {site.lon[1]} '
            f'AND year(CAST("OBSERVATION DATE" AS DATE)) >= {YEAR_MIN}' + project)


def _season_sql(date: str) -> str:
    return (f"CASE WHEN month({date}) IN (12, 1, 2) THEN 'winter' WHEN month({date}) IN (3, 4, 5) THEN 'spring' "
            f"WHEN month({date}) IN (8, 9, 10) THEN 'fall' ELSE 'other' END")


def _load_base(con, sed_file, site: Site) -> None:
    """Complete Stationary/Traveling checklists in the box, from the sampling file (so zeros exist)."""
    con.execute(f"""
        CREATE TEMP TABLE base AS
        SELECT "SAMPLING EVENT IDENTIFIER"                               AS checklist_id,
               COALESCE("GROUP IDENTIFIER", "SAMPLING EVENT IDENTIFIER") AS group_id,
               TRY_CAST(substr("SAMPLING EVENT IDENTIFIER", 2) AS BIGINT) AS id_num,
               "OBSERVER ID" AS observer_id, "LOCALITY ID" AS locality_id, "LOCALITY" AS locality,
               "LOCALITY TYPE" AS locality_type,
               CAST("LATITUDE" AS DOUBLE) AS latitude, CAST("LONGITUDE" AS DOUBLE) AS longitude,
               CAST("OBSERVATION DATE" AS DATE) AS obs_date,
               CAST("TIME OBSERVATIONS STARTED" AS TIME) AS start_time,
               "PROTOCOL CODE" AS protocol,
               CAST("DURATION MINUTES" AS INTEGER) AS duration_min,
               COALESCE(CAST("EFFORT DISTANCE KM" AS DOUBLE), 0) AS distance_km,
               CAST("NUMBER OBSERVERS" AS INTEGER) AS n_observers,
               "PROJECT NAMES" AS project_names
        FROM read_csv('{_q(sed_file)}', delim='\t', header=true, quote='', escape='', all_varchar=true)
        WHERE {_where(site)}
          {'AND CAST("ALL SPECIES REPORTED" AS INTEGER) = 1' if site.complete_only else ''}
          AND "PROTOCOL CODE" IN ('P21', 'P22')
          AND "DURATION MINUTES" IS NOT NULL AND "NUMBER OBSERVERS" IS NOT NULL
          AND "TIME OBSERVATIONS STARTED" IS NOT NULL
    """)


def _load_sightings(con, site: Site) -> None:
    """Per-checklist species total, and the records of every candidate species, from the observations table."""
    con.execute(f"""
        CREATE TEMP TABLE agg AS
        SELECT "SAMPLING EVENT IDENTIFIER" AS cid,
               COUNT(DISTINCT "COMMON NAME") FILTER (WHERE "CATEGORY" = 'species' AND "APPROVED") AS n_species,
               bool_or("HAS MEDIA") AS any_media
        FROM src.main.ebd WHERE {_where(site)} GROUP BY 1
    """)
    targets = ", ".join(f"'{_q(s)}'" for s in CANDIDATE_SCI)
    con.execute(f"""
        CREATE TEMP TABLE sp_agg AS
        SELECT "SAMPLING EVENT IDENTIFIER" AS cid, "SCIENTIFIC NAME" AS species,
               ANY_VALUE("COMMON NAME") AS common_name,
               bool_or(NOT "APPROVED") AS unapproved, bool_or("REVIEWED") AS reviewed, bool_or("HAS MEDIA") AS has_media,
               SUM(TRY_CAST("OBSERVATION COUNT" AS INTEGER)) FILTER (WHERE "OBSERVATION COUNT" <> 'X') AS n
        FROM src.main.ebd
        WHERE {_where(site)} AND "CATEGORY" IN ('species', 'issf') AND "SCIENTIFIC NAME" IN ({targets})
        GROUP BY 1, 2
    """)


def _dedup_and_derive(con) -> None:
    """One checklist per shared group, species records moved to the kept copy, season and observer skill added."""
    con.execute("""
        CREATE TEMP TABLE j AS
        SELECT b.*, COALESCE(a.n_species, 0) AS n_species, COALESCE(a.any_media, FALSE) AS any_media
        FROM base b LEFT JOIN agg a ON a.cid = b.checklist_id
    """)
    con.execute("""
        CREATE TEMP TABLE dedup AS
        WITH g AS (
            SELECT group_id, COUNT(*) AS n_group_members,
                   string_agg(DISTINCT observer_id, ';' ORDER BY observer_id) AS group_observers,
                   MAX(n_species) AS n_species, bool_or(any_media) AS any_media
            FROM j GROUP BY group_id
        ),
        rep AS (
            SELECT * EXCLUDE (n_species, any_media)
            FROM j QUALIFY row_number() OVER (PARTITION BY group_id ORDER BY id_num, checklist_id) = 1
        )
        SELECT rep.*, g.* EXCLUDE (group_id) FROM rep JOIN g USING (group_id)
    """)
    con.execute("""
        CREATE TABLE detections AS
        SELECT r.checklist_id, s.species, ANY_VALUE(s.common_name) AS common_name,
               bool_or(s.unapproved) AS unapproved, bool_or(s.reviewed) AS reviewed,
               bool_or(s.has_media) AS has_media, MAX(s.n) AS count
        FROM sp_agg s JOIN base b ON b.checklist_id = s.cid JOIN dedup r ON r.group_id = b.group_id
        GROUP BY r.checklist_id, s.species
    """)
    con.execute(f"""
        CREATE TABLE checklists AS
        WITH d AS (
            SELECT *, year(obs_date) AS year, month(obs_date) AS month, dayofyear(obs_date) AS day_of_year,
                   weekofyear(obs_date) AS week,
                   CASE WHEN dayofweek(obs_date) IN (0, 6) THEN 1 ELSE 0 END AS is_weekend,
                   hour(start_time) + minute(start_time) / 60.0 AS start_hour,
                   {_season_sql('obs_date')} AS season,
                   CASE WHEN month(obs_date) = 12 THEN year(obs_date) + 1 ELSE year(obs_date) END AS season_year,
                   ln(1 + n_species / (GREATEST(duration_min, 15) / 60.0)) AS lsph
            FROM dedup
        ),
        s AS (
            SELECT *, SUM(lsph) OVER w AS tot, COUNT(*) OVER w AS n_obs_lists FROM d
            WINDOW w AS (PARTITION BY observer_id)
        )
        SELECT s.* EXCLUDE (lsph, tot, id_num, n_obs_lists),
               CASE WHEN n_obs_lists >= 6 THEN (tot - lsph) / (n_obs_lists - 1) END AS observer_skill,
               CASE season WHEN 'winter' THEN date_diff('day', make_date(season_year - 1, 12, 1), obs_date)
                           WHEN 'spring' THEN date_diff('day', make_date(year, 3, 1), obs_date)
                           WHEN 'fall'   THEN date_diff('day', make_date(year, 8, 1), obs_date) END AS season_day,
               COALESCE(project_names LIKE '%International Shorebird Survey%', FALSE) AS is_iss,
               COALESCE(project_names LIKE '%Audubon Coastal Bird Survey%', FALSE)    AS is_acbs,
               FALSE AS cbc_day,
               0.0   AS tide_m
        FROM s
    """)


def _build(con, src_db, sed_file, site: Site) -> None:
    con.execute(f"ATTACH '{_q(src_db)}' AS src (READ_ONLY)")
    _load_base(con, sed_file, site)
    _load_sightings(con, site)
    _dedup_and_derive(con)


def build_site(site: Site, src_db, sed_file, rebuild: bool = False) -> Path:
    """Write data/northern/<site>.duckdb (tables checklists, detections, locality_habitat, build_info)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{site.name}.duckdb"
    if out.exists() and not rebuild:
        return out
    tmp = out.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    with duckdb.connect(str(tmp)) as con:
        _build(con, src_db, sed_file, site)

        loc = con.execute("""SELECT locality_id, ANY_VALUE(locality) AS locality, AVG(latitude) AS lat,
                                    AVG(longitude) AS lon, COUNT(*) AS n_checklists
                             FROM base GROUP BY locality_id""").df()
        loc = classify_localities(loc)
        overrides = OUT_DIR / f"{site.name}_overrides.csv"
        if overrides.exists():          # columns: locality_id, habitat_class, zone
            ov = pd.read_csv(overrides, dtype=str).set_index("locality_id")
            loc = loc.set_index("locality_id")
            loc.update(ov[["habitat_class", "zone"]])
            loc = loc.reset_index()
        loc.sort_values("n_checklists", ascending=False).to_csv(OUT_DIR / f"{site.name}_localities.csv", index=False)
        con.register("loc_df", loc)
        con.execute("CREATE TABLE locality_habitat AS SELECT * FROM loc_df")
        con.execute("""CREATE OR REPLACE TABLE checklists AS
                       SELECT c.*, h.habitat_class, h.zone FROM checklists c
                       LEFT JOIN locality_habitat h USING (locality_id)""")
        info = {"site": site.name, "box_lat": site.lat, "box_lon": site.lon, "source_db": str(src_db),
                "release": Path(sed_file).parent.name, "year_min": YEAR_MIN}
        con.execute("CREATE TABLE build_info AS SELECT ? AS json", [json.dumps(info)])
    tmp.replace(out)
    return out


def compare_with_notebook01(src_db, sed_file, species: str = "Calidris alba") -> pd.DataFrame:
    """Build Dauphin Island with this module and compare, column by column, with notebook 01's tables
    (the checklists zero-filled for one species, so the detections are compared too).

    Habitat, zone, tide and count-day flags are left out: notebook 01 has its own rules for those.
    Returns one row per column with the number of differing checklists (all should be 0).
    """
    box = Site("dauphin_check", "Dauphin Island", (30.20, 30.29), (-88.36, -88.05))
    with duckdb.connect() as con:
        _build(con, src_db, sed_file, box)
        mine = con.execute(sp.species_sql(species)).df()
    theirs = sp.load_species(species)
    a, b = (d.set_index("checklist_id").sort_index() for d in (mine, theirs))
    rows = [{"column": "checklist_id (rows in only one table)", "differences": len(a.index.symmetric_difference(b.index))}]
    ids = a.index.intersection(b.index)
    skip = {"tide_m", "cbc_day", "habitat_class", "zone"}
    for col in [c for c in a.columns if c in b.columns and c not in skip]:
        x, y = a.loc[ids, col], b.loc[ids, col]
        both_null = x.isna() & y.isna()
        if pd.api.types.is_float_dtype(x) or pd.api.types.is_float_dtype(y):
            same = (x.astype(float) - y.astype(float)).abs() < 1e-9
        else:
            same = x.astype(str) == y.astype(str)
        rows.append({"column": col, "differences": int((~(same.fillna(False).astype(bool) | both_null)).sum())})
    return pd.DataFrame(rows)
