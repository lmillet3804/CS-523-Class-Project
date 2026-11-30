# Why these species

The analysis covers 14 species. In short:

1. **Sanderling came first.** The pipeline was designed around it.
2. **The other candidates are the island's most common birds.** They are the union of two top-10 lists from the cleaned Dauphin Island data: most often reported, and most individuals counted. That gave 15 candidates.
3. **Each candidate had to pass a data check.** It needed enough winter checklists, detections and years in the habitat it uses. 14 passed. Black Skimmer did not.

The settings for each species (habitat, tide term, northern comparison) are explained in [`src/species_decisions.md`](../src/species_decisions.md). This document explains why these birds were chosen.

## 1. Sanderling: the species the method was built on

The original design (the "Sanderling at Dauphin Island" design doc) chose one species for these reasons:

- **Easy to identify and conspicuous.** Misidentification is rare, so most of the noise comes from effort and observers, which is the bias the project studies (RQ2, RQ3).
- **Tied to one habitat.** It winters on the outer beaches and feeds in the swash, so restricting to beach checklists makes a zero mean "looked and didn't see one." Tide is a real covariate for it.
- **Present all winter.** It is common on the Alabama coast in winter, spring and fall ([Alabama Birding Trails](https://alabamabirdingtrails.com/bird/sanderling)), so the December–February window has birds settled in place.
- **Independent data to check against.** The Dauphin Island Christmas Bird Count (CBC) counts it every winter. The International Shorebird Survey and the 2023 continental shorebird analysis ([Smith et al. 2023](https://academic.oup.com/condor/article/125/2/duad003/7025616)) give outside trends.
- **Known in Ontario.** It is a Great Lakes migrant, so RQ4's northern comparison is possible.
- **Abundant in the data.** It is 5th by individuals counted on the island (159,368 birds), though only about 30th by share of checklists. It comes in flocks, in one habitat.

## 2. Candidate list: the island's most common birds

To widen RQ1 beyond one bird, we ranked every species in the cleaned checklists. These were all 31,488 complete, Stationary or Traveling checklists in the study box, all year, 2003–2026, with shared checklists merged. We ranked them two ways:

| # | Share of checklists (how often reported) | Individuals counted (how many) |
|---|---|---|
| 1 | Laughing Gull (55.4%) | Laughing Gull (675,156) |
| 2 | Brown Pelican (55.4%) | Brown Pelican (343,733) |
| 3 | Northern Mockingbird (54.7%) | Royal Tern (278,030) |
| 4 | Mourning Dove (52.4%) | Double-crested Cormorant (248,807) |
| 5 | Blue Jay (45.7%) | **Sanderling** (159,368) |
| 6 | Great Blue Heron (44.8%) | Black Skimmer (77,766) |
| 7 | Northern Cardinal (40.4%) | Mourning Dove (76,498) |
| 8 | Osprey (39.3%) | Red-winged Blackbird (73,343) |
| 9 | Red-winged Blackbird (38.7%) | Dunlin (68,866) |
| 10 | Royal Tern (35.5%) | European Starling (62,156) |

The two lists together give **15 species**, the `CANDIDATES` in [`src/species_profiles.py`](../src/species_profiles.py). Picking common species was deliberate:

- **Statistical power.** A trend from opportunistic data needs hundreds of detections. Rare birds give intervals too wide to say anything. The cutoffs come from the sample-size experiment in notebook 05.
- **Every species has an outside check.** All 15 are in the Audubon CBC Trend Viewer's Alabama stratum and in the raw Dauphin Island CBC counts. So every result can be checked against a structured survey.
- **A spread of habitats and life histories.** The 15 sort into three groups that bias differently:
  - **Beach and coastal waterbirds:** Sanderling, Dunlin, Laughing Gull, Brown Pelican, Royal Tern and Black Skimmer, plus Double-crested Cormorant, which is on open water all around the island.
  - **Generalists found in every zone:** Great Blue Heron, Osprey, Red-winged Blackbird and European Starling.
  - **Woodland and town birds:** Northern Mockingbird, Northern Cardinal, Blue Jay and Mourning Dove.

  This lets us test whether corrections built for a beach shorebird carry over to birds with different habitat and detection problems (RQ2, RQ3).
- **Migrants and residents together.** RQ1 asks about migratory populations. Wintering migrants (Sanderling, Dunlin, cormorant, heron, blackbird) are the focus. Year-round residents (cardinal, mockingbird, Blue Jay, dove) are a contrast group: if they "decline" by the same amount, the shared cause is more likely a change in birding than in the birds.
- **Two ways to rank.** The share ranking favours birds seen in ones and twos everywhere. The count ranking favours flocking waterbirds. Using both keeps either kind from crowding out the other.

## 3. Readiness check: 14 of 15 pass

Each candidate was profiled for the habitat it actually uses in winter, then counted in `species_readiness.ipynb`. **Ready** means at least 600 checklists, 200 detections and 8 usable years (at least 30 checklists each).

| Species | Habitat analysed | Winter checklists | Detections | Usable years |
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
| ~~Black Skimmer~~ | beach | 895 | **111** | 9 |

**Black Skimmer was dropped.** It ranks high by individuals because of a few huge, irregular flocks. On winter beach checklists it has only 111 detections, and 125 across all habitats, so most years would rest on a handful of sightings. Its profile can be added later without rebuilding the database, because notebook 01 builds tables for every candidate.

## Why winter for every species

All 14 are analysed in December–February:

- **The CBC can check every species.** The count is held in late December or early January.
- **Migrants are settled.** Sanderling, Dunlin, Laughing Gull, the cormorant, the heron and the blackbird are on the island for the whole window.
- **Residents avoid the spring rush.** For cardinal, mockingbird, Blue Jay and dove, winter avoids spring, when birders crowd the woodlots for migrants and change the effort pattern.

## Northern comparison (RQ4): 5 of the 14

RQ4 only makes sense for a bird that passes through Ontario and also winters on the northern Gulf coast. Five species have cited evidence or a shared flyway population, plus enough Ontario fall data: Sanderling, Dunlin, Double-crested Cormorant, Great Blue Heron and Red-winged Blackbird. The other nine are residents, rare in Ontario, or have no source linking Ontario birds to the Gulf. The table and citations are in `species_decisions.md`, section M6.

## Caveats

- **Common birds are not a random sample.** The results describe the island's most-reported species, not migratory birds in general. A declining species that is now rare would not make either top-10 list.
- **Commonness was measured on the same data that is analysed.** The lists come from 2003–2026 totals, so a species common early and rare late could still qualify. Selection used totals, not trends, but totals are dominated by recent years with more checklists. That slightly favours species doing well now.
- **Not every species is a migrant.** European Starling is introduced and mostly resident, and the woodland four are residents. They serve RQ2 and RQ3 (bias) more than RQ1 (migratory change).
- **The habitat labels shape the beach and woodland groups.** The calls still open on hotspot labels (Airport, Golf Club) affect only the woodland and town species. They are listed in `species_decisions.md`, section M3.
