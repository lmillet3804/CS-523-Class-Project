"""Study sites and their locality rules. Edit here to add or change a site."""
from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Site:
    name: str
    label: str
    lat: tuple          # (min, max)
    lon: tuple          # (min, max)
    project: str = ""   # keep only checklists of this eBird project (e.g. the ISS)
    complete_only: bool = True


# Great Lakes beaches with many fall Sanderling checklists and clearly different volumes.
# Boxes are approximate: check data/northern/<site>_localities.csv after building.
SITES = (
    Site("presquile", "Presqu'ile (Lake Ontario)", (43.97, 44.03), (-77.76, -77.66)),
    Site("hamilton_beach", "Hamilton beach strip (Lake Ontario)", (43.24, 43.32), (-79.82, -79.74)),
    Site("rondeau", "Rondeau (Lake Erie)", (42.24, 42.33), (-81.95, -81.82)),
)

# Every International Shorebird Survey checklist in Ontario, for the regional reference in notebook 05 (C16).
# The ISS counts every shorebird, so its checklists show true zeros for shorebirds even when eBird marks them
# incomplete (most historic Ontario Shorebird Survey counts are); they are kept.
ONTARIO_ISS = Site("ontario_iss", "Ontario ISS, all sites", (41.6, 57.0), (-95.2, -74.3),
                   project="International Shorebird Survey", complete_only=False)

# A locality counts as beach if its NAME matches. Never based on whether Sanderlings were seen there.
BEACH_NAME = re.compile(r"beach|owen point|gull island|sandbar|lakewatch|van wagner", re.I)
N_ZONES = 5             # the busiest beach localities each form their own zone


def assign_zones(loc: pd.DataFrame, beach: pd.Series) -> pd.DataFrame:
    """Set habitat_class and zone from a True/False 'is beach' column, however it was decided."""
    loc = loc.copy()
    loc["habitat_class"] = beach.map({True: "beach", False: "other"})
    busiest = loc[beach].nlargest(N_ZONES, "n_checklists")["locality_id"]
    loc["zone"] = "not_beach"
    loc.loc[beach, "zone"] = "other_beach"
    own = loc["locality_id"].isin(busiest)
    loc.loc[own, "zone"] = loc.loc[own, "locality_id"]
    return loc


def classify_localities(loc: pd.DataFrame) -> pd.DataFrame:
    """The keyword rule: add habitat_class ('beach' or 'other') and zone to a table of localities."""
    return assign_zones(loc, loc["locality"].fillna("").str.contains(BEACH_NAME))
