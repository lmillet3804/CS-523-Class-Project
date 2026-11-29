"""One settings profile per species. Running a new species means adding a profile here, not new code.

What a profile decides (everything else, from filters to bootstrap, is shared by every species):

    season            the window the trend is read in ('winter' = Dec-Feb, 'fall' = Aug-Oct, 'spring' = Mar-May)
    habitat           habitat_class(es) kept (notebook 01's labels), or None for every habitat
    terms             model terms (trend_pipeline.TERMS); 'tide' only for birds that feed at the water's edge
    std_zone          zone of the standard checklist; must be a zone the species uses
    min_checklists    checklists a season-year needs to be estimated
    structured        the structured surveys (Audubon Coastal Bird Survey, ISS) target the species: they are left out
                      of the main analysis (notebook 03 shows it as a step) and notebook 04 uses them as a reference
    shorebird         counted by the International Shorebird Survey: ISS references in notebooks 04 and 05
    coastal           shore bird: notebook 03 adds the Hurricane Sally and shoreline-rule checks
    northern_sites    Ontario sites (ontario_process.sites) for notebook 05; empty = notebook 05 is skipped
    northern_season   season of the northern comparison
    naturecounts      the species' code on NatureCounts (State of Canada's Birds, https://naturecounts.ca/nc/socb-epoc/
                      species.jsp?sp=<code>); its trends are rows of src/reference/published_trends.csv

CANDIDATES are all species the database is built for (notebook 01 and the CBC extract), so a profile can be
added later without rebuilding. PROFILES are the approved ones; `run_species.py --all` runs those.
"""
from __future__ import annotations

from dataclasses import dataclass

# (common name, scientific name as in the 2026 eBird taxonomy)
CANDIDATES = (
    ("Sanderling", "Calidris alba"),
    ("Dunlin", "Calidris alpina"),
    ("Laughing Gull", "Leucophaeus atricilla"),
    ("Brown Pelican", "Pelecanus occidentalis"),
    ("Royal Tern", "Thalasseus maximus"),
    ("Black Skimmer", "Rynchops niger"),
    ("Double-crested Cormorant", "Nannopterum auritum"),
    ("Great Blue Heron", "Ardea herodias"),
    ("Osprey", "Pandion haliaetus"),
    ("Red-winged Blackbird", "Agelaius phoeniceus"),
    ("Northern Mockingbird", "Mimus polyglottos"),
    ("Northern Cardinal", "Cardinalis cardinalis"),
    ("Blue Jay", "Cyanocitta cristata"),
    ("Mourning Dove", "Zenaida macroura"),
    ("European Starling", "Sturnus vulgaris"),
)
CANDIDATE_SCI = tuple(s for _, s in CANDIDATES)
ONTARIO_SITES = ("presquile", "hamilton_beach", "rondeau")
SHORE_TERMS = ("effort", "season", "habitat", "detect", "tide", "skill")     # birds that feed at the water's edge
NO_TIDE = ("effort", "season", "habitat", "detect", "skill")
WOODS_TOWN = ("woodland", "town")


@dataclass(frozen=True)
class SpeciesProfile:
    slug: str
    common: str
    sci: str
    season: str = "winter"
    habitat: str | tuple | None = "beach"
    terms: tuple = SHORE_TERMS
    std_zone: str | None = "central_beach"
    min_checklists: int = 30
    structured: bool = False
    shorebird: bool = False
    coastal: bool = False
    northern_sites: tuple = ()
    northern_season: str = "fall"
    naturecounts: str = ""
    why: str = ""                       # one line: the reason for the choices above


# Approved profiles (decisions M1, M2, M5 and M6 in the work spec; the evidence is in species_readiness.ipynb
# and species_decisions.md). Every species is analysed in winter, so the Christmas Bird Count can
# check it. Black Skimmer is not approved: too thin (see species_decisions.md).
PROFILES = {p.slug: p for p in (
    SpeciesProfile(
        "sanderling", "Sanderling", "Calidris alba",
        structured=True, shorebird=True, coastal=True, northern_sites=ONTARIO_SITES, naturecounts="sander",
        why="Winters on the outer beaches and feeds in the swash, so beach checklists and tide matter; "
            "passes the Great Lakes in fall."),
    SpeciesProfile(
        "dunlin", "Dunlin", "Calidris alpina",
        structured=True, shorebird=True, coastal=True, northern_sites=ONTARIO_SITES, naturecounts="dunlin",
        why="Shorebird of beaches and flats; on 36% of winter beach checklists, 5-7% in woodland and town. Feeds at the "
            "water's edge, so tide is in the model."),
    SpeciesProfile(
        "laughing_gull", "Laughing Gull", "Leucophaeus atricilla", terms=NO_TIDE,
        structured=True, coastal=True, naturecounts="laugul",
        why="Beach and harbour gull; 73% of winter beach checklists, 15-24% inland. Rare in Ontario."),
    SpeciesProfile(
        "brown_pelican", "Brown Pelican", "Pelecanus occidentalis", terms=NO_TIDE,
        structured=True, coastal=True, naturecounts="brnpel",
        why="Seen from the beaches (88% of winter beach checklists); fishes offshore, so no tide term. Not in Ontario."),
    SpeciesProfile(
        "royal_tern", "Royal Tern", "Thalasseus maximus", terms=NO_TIDE,
        structured=True, coastal=True, naturecounts="",
        why="Roosts on the beaches and fishes offshore; 63% of winter beach checklists, 10-13% inland. Not in Ontario."),
    SpeciesProfile(
        "double_crested_cormorant", "Double-crested Cormorant", "Nannopterum auritum", habitat=None, terms=NO_TIDE,
        structured=True, coastal=True, northern_sites=ONTARIO_SITES, naturecounts="doccor",
        why="On open water all around the island (30-86% of winter checklists in every zone), so all habitats with "
            "the zone term."),
    SpeciesProfile(
        "great_blue_heron", "Great Blue Heron", "Ardea herodias", habitat=None, terms=NO_TIDE,
        northern_sites=ONTARIO_SITES, naturecounts="grbher3",
        why="Generalist of every wet edge (28-72% of winter checklists in every zone): all habitats."),
    SpeciesProfile(
        "osprey", "Osprey", "Pandion haliaetus", habitat=None, terms=NO_TIDE, naturecounts="osprey",
        why="Fishes the bays and Gulf from anywhere on the island (9-51% by zone): all habitats."),
    SpeciesProfile(
        "red_winged_blackbird", "Red-winged Blackbird", "Agelaius phoeniceus", habitat=None, terms=NO_TIDE,
        northern_sites=ONTARIO_SITES, naturecounts="rewbla",
        why="Marsh, town and woodland edges (6-36% by zone, no single habitat dominates): all habitats."),
    SpeciesProfile(
        "european_starling", "European Starling", "Sturnus vulgaris", habitat=None, terms=NO_TIDE, naturecounts="eursta",
        why="Town, marina and beach flocks (14-55% by zone); woodland and town alone leave only 244 winter "
            "detections: all habitats."),
    SpeciesProfile(
        "northern_mockingbird", "Northern Mockingbird", "Mimus polyglottos", habitat=WOODS_TOWN, terms=NO_TIDE,
        std_zone="woodland_central", naturecounts="normoc",
        why="Shrubby woodland and town birds (43% of winter woodland and town checklists; 4% on the west-end beach)."),
    SpeciesProfile(
        "northern_cardinal", "Northern Cardinal", "Cardinalis cardinalis", habitat=WOODS_TOWN, terms=NO_TIDE,
        std_zone="woodland_central", naturecounts="norcar",
        why="Woodland and town (40% of winter checklists there, 6% on beaches)."),
    SpeciesProfile(
        "blue_jay", "Blue Jay", "Cyanocitta cristata", habitat=WOODS_TOWN, terms=NO_TIDE,
        std_zone="woodland_central", naturecounts="blujay",
        why="Woodland and town (45% of winter checklists there, 16% on beaches)."),
    SpeciesProfile(
        "mourning_dove", "Mourning Dove", "Zenaida macroura", habitat=WOODS_TOWN, terms=NO_TIDE,
        std_zone="woodland_central", naturecounts="moudov",
        why="Town and woodland edges (46% of winter checklists there, 35% on beaches)."),
)}


def get_profile(species) -> SpeciesProfile:
    """A profile from itself, its slug ('great_blue_heron') or its common name ('Great Blue Heron')."""
    if isinstance(species, SpeciesProfile):
        return species
    key = str(species).strip().lower().replace(" ", "_").replace("-", "_")
    if key not in PROFILES:
        raise KeyError(f"no profile for {species!r}; approved: {', '.join(PROFILES)}")
    return PROFILES[key]
