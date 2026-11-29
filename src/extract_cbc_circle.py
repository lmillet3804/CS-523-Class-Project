"""Extract the Dauphin Island Christmas Bird Count (circle ALDI) from Audubon's raw CBC download.

    python src/extract_cbc_circle.py [path/to/CBC_Data_Request.zip]

The path defaults to CBC_RAW_ZIP in .env. The zip is read directly (nothing is unpacked).

Writes into DATA_DIR (git-ignored; Audubon's terms govern redistribution):

    cbc_dauphin_island.csv          one row per count: date, Sanderlings, party-hours  (notebook 04, tier B2)
    cbc_dauphin_island_effort.csv   hours and distance by mode, so party-hours can be re-added by hand
    cbc_dates.csv                   count days, which notebook 01 flags so they can be excluded
    cbc_dauphin_island_source.txt   source file name and SHA-256

Party-hours = sum of `hours` over the travel modes in the "Effort Many Types" report. Feeder-watching and
nocturnal hours are reported separately by Audubon and are not included.

The script stops with an error if any integrity check fails.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import sys
import zipfile
from pathlib import Path

import pandas as pd

import sanderling_pipeline as sp

CIRCLE = "ALDI"
SPECIES_REPORT = "CBC_Circle_Species_Report.csv"
EFFORT_REPORT = "CBC_Effort_Many_Types_Report.csv"


def circle_rows(zf: zipfile.ZipFile, report: str):
    """Yield the rows of one report that belong to the circle, as dicts."""
    names = [n for n in zf.namelist() if n.endswith(report)]
    assert len(names) == 1, f"expected exactly one *{report} in the zip, found {names}"
    with zf.open(names[0]) as raw:
        for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")):
            if row["abbrev"] == CIRCLE:
                yield row


def extract(zip_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (one row per count, effort by mode)."""
    dates: dict[int, set[str]] = {}
    sanderling: dict[int, list[str]] = {}
    with zipfile.ZipFile(zip_path) as zf:
        for r in circle_rows(zf, SPECIES_REPORT):          # ~1.3 GB, takes a minute or two
            yr = int(r["count_yr"])
            dates.setdefault(yr, set()).add(r["cnt_dt"])
            if r["sci_name"] == sp.SPECIES_SCI:
                sanderling.setdefault(yr, []).append(r["how_many"])
        effort = pd.DataFrame(list(circle_rows(zf, EFFORT_REPORT)))

    assert dates, f"no rows for circle {CIRCLE}"
    effort = effort[["count_yr", "description", "hours", "distance"]].astype(
        {"count_yr": int, "hours": float, "distance": float})
    assert not effort.duplicated(["count_yr", "description"]).any(), "a mode is listed twice in one count"
    hours = effort.groupby("count_yr")["hours"].sum()

    rows = []
    for yr in sorted(dates):
        assert len(dates[yr]) == 1, f"count {yr} has several dates: {dates[yr]}"
        values = sanderling.get(yr, [])
        assert len(values) <= 1, f"count {yr} has several Sanderling rows: {values}"
        date = pd.to_datetime(next(iter(dates[yr])), format="%m/%d/%Y %H:%M:%S")
        notes = [] if values else ["no Sanderling row: counted as 0"]
        if yr not in hours.index:
            notes.append("no effort reported")
        rows.append({"count_date": date.date().isoformat(),
                     "sanderling_count": int(values[0]) if values else 0,
                     "party_hours": hours.get(yr, float("nan")),
                     "notes": "; ".join(notes),
                     "count_number": yr,
                     "season_year": date.year + (date.month == 12)})
    return pd.DataFrame(rows), effort.sort_values(["count_yr", "description"])


def check(counts: pd.DataFrame) -> None:
    """Integrity checks. Count N is held in the winter that starts in year 1899 + N."""
    n = counts["count_number"]
    assert list(n) == list(range(n.min(), n.max() + 1)), "gap in count numbers"
    assert not counts["season_year"].duplicated().any(), "two counts in one winter"
    assert (counts["season_year"] == 1900 + n).all(), "count date disagrees with count number"
    assert pd.to_datetime(counts["count_date"]).dt.month.isin([12, 1]).all(), "count outside Dec/Jan"
    assert (counts["sanderling_count"] >= 0).all(), "negative count"
    assert (counts["party_hours"].dropna() > 0).all(), "zero party-hours"


def main(argv: list[str]) -> None:
    src = argv[0] if argv else os.getenv("CBC_RAW_ZIP")
    if not src or not Path(src).is_file():
        sys.exit("Give the CBC data request zip as an argument or set CBC_RAW_ZIP in .env")
    zip_path = Path(src)

    counts, effort = extract(zip_path)
    check(counts)

    with open(zip_path, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    sp.DATA_DIR.mkdir(parents=True, exist_ok=True)
    counts.to_csv(sp.DATA_DIR / "cbc_dauphin_island.csv", index=False)
    effort.to_csv(sp.DATA_DIR / "cbc_dauphin_island_effort.csv", index=False)
    counts[["count_date"]].rename(columns={"count_date": "date"}).to_csv(sp.DATA_DIR / "cbc_dates.csv", index=False)
    (sp.DATA_DIR / "cbc_dauphin_island_source.txt").write_text(f"{zip_path.name}\nsha256 {digest}\n")

    print(f"all checks passed: {len(counts)} counts, winters "
          f"{counts.season_year.min()}-{counts.season_year.max()}")
    print(f"counts without effort: {int(counts.party_hours.isna().sum())}; "
          f"counts without a Sanderling row: {int((counts.sanderling_count == 0).sum())}")
    recent = counts[counts.season_year >= 2012].assign(
        per_party_hour=lambda d: (d.sanderling_count / d.party_hours).round(2))
    print(recent[["count_date", "season_year", "sanderling_count", "party_hours", "per_party_hour"]]
          .to_string(index=False))
    print(f"written to {sp.DATA_DIR}")


if __name__ == "__main__":
    main(sys.argv[1:])
