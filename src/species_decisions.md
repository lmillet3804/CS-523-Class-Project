# Species decisions (M1–M6)

These are the decisions behind `species_profiles.py`, with the evidence for each. They are drafts for the team to review; change a profile and rerun `python src/run_species.py <species>` to see the effect.

Sources: data counts are from `species_readiness.ipynb` (written to `results/summary/`). Citations were accessed on 2026-11-29; the trend numbers themselves are in `reference/published_trends.csv`.

## M1. Species list: 14 of the 15 candidates

All 14 approved species are **ready** in winter for the habitat their profile keeps. Ready means at least 600 checklists, 200 detections and 8 usable years; the limits come from the sample-size experiment in notebook 05.

| Species | Habitat kept | Winter checklists | Detections | Usable years |
|---|---|---|---|---|
| Sanderling | beach | 1,202 | 751 | 14 |
| Dunlin | beach | 1,202 | 429 | 14 |
| Laughing Gull | beach | 1,202 | 875 | 14 |
| Brown Pelican | beach | 1,202 | 1,056 | 14 |
| Royal Tern | beach | 1,202 | 760 | 14 |
| Double-crested Cormorant | all | 3,209 | 1,657 | 15 |
| Great Blue Heron | all | 3,209 | 1,564 | 15 |
| Osprey | all | 3,158 | 1,058 | 14 |
| Red-winged Blackbird | all | 3,209 | 894 | 15 |
| European Starling | all | 3,158 | 640 | 14 |
| Northern Mockingbird | woodland + town | 1,792 | 779 | 13 |
| Northern Cardinal | woodland + town | 1,792 | 718 | 13 |
| Blue Jay | woodland + town | 1,792 | 800 | 13 |
| Mourning Dove | woodland + town | 1,792 | 833 | 13 |

**Dropped: Black Skimmer.** It is only marginal in every habitat: on beaches, 895 winter checklists but just 111 detections, with 9 usable years; in all habitats, 125 detections. Its flocks are irregular, so most years would rest on a handful of sightings.

## M2. Profiles: how each setting was chosen

- **Season:** winter for every species (see M5).
- **Habitat:** chosen from where the species is found in winter, by habitat class and by zone (readiness notebook, section 1). The point is that a zero should mean something:
    - **Beach species** (Sanderling, Dunlin, Laughing Gull, Brown Pelican, Royal Tern): found on 36–88% of beach checklists and much less often inland.
    - **All habitats** (Double-crested Cormorant, Great Blue Heron, Osprey, Red-winged Blackbird, European Starling): found in every zone, with no single habitat dominating. The zone term handles the differences. Starling is here because woodland and town alone leave only 244 detections.
    - **Woodland and town** (Northern Mockingbird, Northern Cardinal, Blue Jay, Mourning Dove): 40–46% of woodland and town checklists, and 6–35% of beach checklists.
- **Detection terms:** all species get effort, season day, zone, start time, weekend and observer skill. **Tide** only goes in for Sanderling and Dunlin, which feed at the water's edge. Pelicans, terns, gulls and cormorants fish or loaf without following the tide, so for them a tide term would only drop checklists that have no tide reading.
- **Standard zone:** zone is an additive term, so it scales the index and leaves the trend almost unchanged. It is set to a busy zone the species uses: `central_beach` for beach and all-habitat species, `woodland_central` for the woodland and town birds.
- **Structured surveys** (`structured`: the Audubon Coastal Bird Survey and ISS are left out of the main analysis and used as notebook 04's tier A):
    - Applies to the coastal waterbirds and shorebirds these surveys target.
    - The ISS tier also needs `shorebird`, which is set only for Sanderling and Dunlin.
    - For landbirds, heron and Osprey the survey checklists stay in, like any other complete checklist.
- **Coastal checks** (`coastal`: notebook 03's Hurricane Sally row, plus the 200 m shoreline row for beach species): set for the beach species and the cormorant.
- **Minimum 30 checklists per year:** kept for every species. The readiness counts show every approved profile has 13–15 usable years at this bar, so a higher one isn't needed.

## M3. Habitat labels: changes made and calls left to you

`data/locality_habitat_overrides.csv` (git-ignored, because it holds eBird locality IDs) fixes three hotspots that the keyword rule called *mixed*. All three become woodland (`woodland_central`), which changes 10 checklists in all. Beach labels are unchanged, so Sanderling reproduces exactly.

| Locality | Reason |
|---|---|
| Dauphin Island Bird Sanctuaries – Longfellow Reserve | bird-sanctuary woodlot |
| Dauphin Island Bird Sanctuaries – Gorgas Swamp | bird-sanctuary swamp forest |
| Dauphin Island--? Park | same pin as Bayou Heron Park (woodland) |

Calls left to you, because they need local knowledge:

- **Dauphin Island--Airport** (3,799 checklists) is labelled woodland, because "airport" is in the woodland keyword list. The hotspot also covers marsh edge and open ground by Aloe Bay. Relabelling it would move about a sixth of the woodland checklists. That affects the four woodland and town species only.
- **Isle Dauphine Golf Club** (324 checklists) is labelled woodland, because "golf" is in the list. It is mostly open turf next to the Gulf beach.
- **"Dauphin Island"** (1,804 checklists, the island-wide hotspot) is *mixed*. So it enters only the all-habitat species, through the `unclassified` zone.

The new woodland and town zones (C6) split by the same longitudes as the beach zones (west of −88.18, east of −88.10). Winter has no woodland checklists in the west part.

## M5. Season: every species in winter

Every profile is analysed in winter (Dec–Feb), for three reasons:

1. The Christmas Bird Count (tiers B1 and B2 of notebook 04) can then check every species.
2. Winter is when the migrants (Sanderling, Dunlin, Laughing Gull, cormorant, heron, blackbird) are settled at Dauphin Island.
3. For residents (cardinal, mockingbird, Blue Jay, dove), winter is as good a window as any and avoids the spring migrant flood into the woodlots.

A breeding-season analysis would need a Breeding Bird Survey download and a new tier B3. It isn't needed for this species list, so none was requested. Published BBS trends (breeding season) are still used, by direction only, in tier C.

## M6. Northern comparisons: 5 species

This is the cited recommendation table from C14. Ontario status comes from the Ontario Field Ornithologists' checklist ([OFO, to June 2022](https://ofo.ca/wp-content/uploads/2026/09/ChecklistOntarioBirds.pdf)) and the [State of Canada's Birds](https://naturecounts.ca/nc/socb-epoc/) species pages. The comparison season is fall (Aug–Oct) at Presqu'ile, Hamilton and Rondeau. Beach species use beach checklists; the others use all habitats.

| Species | Decision | Evidence that Ontario birds use the northern Gulf coast | Ontario fall data (readiness) |
|---|---|---|---|
| Sanderling | **keep** (caveat) | Migrant in Ontario; no source ties Ontario birds to the Gulf. The comparison rests on a shared flyway population ([SOCB](https://naturecounts.ca/nc/socb-epoc/species.jsp?sp=sander)) | ready at all three sites (beach) |
| Dunlin | **keep** | Geolocator-tracked birds stopped over in Ontario and wintered "along the Gulf of Mexico ranging from Mississippi to Mexico" ([Wright et al. 2022](https://journal.afonet.org/vol93/iss2/art10/)). Fall departures from the breeding grounds ran from 7 July to 23 October, so the Aug–Oct window catches only part of the passage | ready at Presqu'ile; thin at Hamilton and Rondeau (beach) |
| Double-crested Cormorant | **keep** | 26 satellite-tagged Georgian Bay breeders wintered in FL (10), LA (5), **AL (4)**, MS (3), SC (3) and GA (1) ([Scherr et al. 2010](https://www.sfu.ca/biology/wildberg/papers/ScherretalWaterbirds2010.pdf)). The strongest link | ready at all three (all habitats) |
| Great Blue Heron | **keep** (caveat) | Band recoveries of herons in general, not this species specifically: "eastern North America south of New York, Florida, California, Louisiana, Texas, Mexico and Cuba" account for 63% of winter recoveries ([Mikuska et al. 1998](https://www.usgs.gov/publications/key-areas-wintering-north-american-herons)). Partial migrant | ready at all three (all habitats) |
| Red-winged Blackbird | **keep** | 91% of northern-banded redwings recovered in mid-winter were in the southern states ([Fankhauser 1968](https://archive.org/download/biostor-233143/biostor-233143.pdf)). Not Ontario-specific | ready at all three (all habitats) |
| Osprey | **skip** | Satellite-tracked US birds (none from Ontario) crossed the Gulf of Mexico or the Caribbean on migration ([Martell et al. 2000](https://www.usgs.gov/publications/migration-strategies-and-wintering-areas-north-american-ospreys-revealed-satellite)). No source shows Ontario birds wintering on the Gulf coast, so a fall-passage comparison would not compare the same birds | — |
| European Starling | **skip** | Only 7% of northern-banded starlings were recovered in the southern states ([Fankhauser 1968](https://archive.org/download/biostor-233143/biostor-233143.pdf)) | — |
| Mourning Dove, Blue Jay | **skip** | No source found linking Ontario birds to the Gulf coast | — |
| Northern Cardinal, Northern Mockingbird | **skip** | Residents ([SOCB](https://naturecounts.ca/nc/socb-epoc/species.jsp?sp=norcar)) | — |
| Laughing Gull | **skip** | Non-breeding visitor in Ontario (OFO) | none at the three sites |
| Brown Pelican, Royal Tern, Black Skimmer | **skip** | Rarities that need documentation in Ontario (OFO) | none |

The Ontario ISS reference (C16) runs for the two shorebirds, Sanderling and Dunlin.

## C15 and M4: published trends

`reference/published_trends.csv` holds 109 rows, one per species, source, region and period. Every number in it was read from the source named in its row, with the URL and access date. Four numbers were checked again against the sources and match: NatureCounts rows for Sanderling, the cormorant and the starling, and the Alabama BBS row for Red-winged Blackbird.

| Source | Rows | What it covers |
|---|---|---|
| [Smith et al. 2023](https://academic.oup.com/condor/article/125/2/duad003/7025616), via the authors' [data release](https://doi.org/10.5281/zenodo.7577409) | 4 | Sanderling and Dunlin, fall migration, 1980–2019 and 2004–2019, survey-wide |
| [NatureCounts, State of Canada's Birds](https://naturecounts.ca/nc/socb-epoc/) | 41 | Canada or continental trends for 12 species, plus "not available" rows for Brown Pelican (Data Deficient), Royal Tern and Black Skimmer (not covered). The 4-letter codes in the work spec don't work; the site uses 6-letter eBird codes (`sander`, `doccor`, ...) |
| [USGS Breeding Bird Survey 1966–2022](https://eesc.usgs.gov/mbr/bbs/specl22.html) | 60 | Alabama and the Southeastern Coastal Plain (BCR 27) for every candidate, plus Ontario for the northern species. Breeding-season trends, so notebook 04 reads them by direction only |
| [USFWS Mourning Dove Population Status 2025](https://www.fws.gov/apps/sites/default/files/documents/2025-08/mourning-dove-population-status-report-2025.pdf) | 4 | Alabama and the Eastern Management Unit |

Not found or not reachable:

- **eBird Status & Trends**: the site blocks automated access.
- **Partners in Flight** trend values: only in an embedded app.
- **Audubon CBC trend pages**: no numeric pages found. Notebook 04 already uses the CBC Trend Viewer download.
- **The historic ISS paper** (Howe et al. 1989).
- **Smith et al. regional trends** for the Southeast or Gulf: the data release has survey-wide trends only.
