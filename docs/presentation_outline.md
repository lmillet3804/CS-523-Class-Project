# Presentation outline

The talk follows one species, Sanderling, through the pipeline step by step, then shows the same pipeline on 14 species. The story: raw eBird counts say Sanderling is stable (+1.8% per year); once effort and habitat are handled, it is declining (−7.9% per year), and independent surveys agree.

21 slides in seven parts. If time is short, cut slides 6, 14 and 19 first. Numbers come from `results/` on the `sanderling-pipeline` branch; the full write-up is `results/summary/progress_report.pdf`.

## Part 1. Questions (slides 1–3)

| #   | Slide              | Key points                                                                                                                                                                  | Visual                                                      |
| --- | ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| 1   | Title              | Project title, team, course                                                                                                                                                 | Photo of Sanderlings on a beach (credit it)                 |
| 2   | Why Dauphin Island | A barrier island on the Gulf coast where migrants land after crossing the Gulf; one of the most-birded places in Alabama. Citizen science gives huge data, but it is uneven | Map of the island with the beach, woodland and town zones   |
| 3   | Research questions | RQ1 population change and causes; RQ2 methods and reliability; RQ3 covariates and bias; RQ4 northern data. Say which slides answer each                                     | RQ list, each with a small color tag reused on later slides |

Research questions:

- **RQ1:** How is the migratory North American bird population changing with time (as indicated by sightings in the migratory hot zone of Dauphin Island)? If there are obvious changes, what might be causing them?
- **RQ2:** What methods ought to be used to strengthen the analysis of a biased citizen science dataset? How can we confirm that our analysis is reliable?
- **RQ3:** What are the most relevant covariates for the analysis of citizen science birdwatching data? How do season, time, and place affect the data? What are the soundest methods for counteracting bias in the dataset?
- **RQ4:** Can we use data from further north (known migration areas of the same species) from the same dataset to support our "population change through time" estimations?

## Part 2. Data (slides 4–6)

| # | Slide | Key points | Visual |
|---|---|---|---|
| 4 | What a checklist is | One birding outing: where, when, how long, how far, how many people, and every species seen. A **complete** checklist lists everything identified, so a missing species means "not detected". This is what makes absence data possible | A mock checklist with the fields labelled |
| 5 | The dataset | eBird Basic Dataset for Alabama: 9.44 M sightings × 52 columns, plus a sampling-event file of 708,063 checklists. Ontario dataset for RQ4. Christmas Bird Count for validation | Small table of sources, rows and size |
| 6 | Effort covariates | Duration, distance, number of observers, protocol, start time, observer skill. Effort changes over time: winter checklists at Dauphin Island rose from 51 in 2012 to 314 in 2026 | Checklists and observers per winter (two small panels) |

## Part 3. Tools (slide 7)

| # | Slide | Key points | Visual |
|---|---|---|---|
| 7 | Tools | DuckDB: queries the 9.4 M-row table on a laptop without loading it into memory. Python: pandas, statsmodels (models), matplotlib (figures), Jupyter. GitHub for code. Claude (Claude Code) helped write and refactor code, run the species batch and gather published trends; we checked its output against sources | Logos or a simple stack diagram; one line on how we checked AI output |

## Part 4. The pipeline, built step by step on Sanderling (slides 8–14)

One ladder chart runs through this part: each slide adds one step and the Sanderling trend moves. Numbers are % per year from `results/sanderling/stage3_step_summary.csv`.

| # | Slide | Key points | Visual |
|---|---|---|---|
| 8 | Naive approach | Add up all Sanderlings reported each winter: +1.8% per year, looks stable. But birding effort grew about sixfold | Raw total count by year; ladder with one point (N0) |
| 9 | Raw data to DuckDB, then filters | 708,063 checklists in Alabama → 51,987 in the study box → 43,716 complete → 42,557 Stationary or Traveling → 42,505 with effort recorded → 31,488 after merging shared checklists. Explain each filter in one phrase | Funnel of the six counts |
| 10 | Per-checklist rate and effort caps | Average per complete checklist instead of totals: −12.1%. Then drop outliers: longer than 5 h, farther than 5 km, more than 10 observers: −10.8% | Ladder: N1, N2 |
| 11 | Locality labelling | A checklist from the woods that lacks a Sanderling says nothing about Sanderlings. Every location gets a habitat class (beach, flats and marsh, woodland, town) from its name and position; Sanderling uses beach only: −10.3%. Structured surveys (ISS, Audubon coastal survey) are set aside for validation: −10.1%. Cite the eBird best-practices guide | Island map with beach localities highlighted; ladder: N3, N4 |
| 12 | Methodology: the model | Two generalized linear models (a hurdle model): a logistic regression for *was it seen*, and a negative-binomial regression for *how many, if seen*. Multiply them for expected count. Fit with year as a category to get one index per year | Diagram: checklist → P(seen) × count if seen → expected count |
| 13 | Adding covariates | Year only: −10.6%. + effort: −8.0% (the biggest model change). + season day and zone: −6.8%. + start time, weekend, tide: −6.9%. + observer skill: −7.5%. + stratified subsampling: −7.9% | Full ladder N0 to M6, with intervals |
| 14 | From yearly index to % per year | Predict each year for one standard checklist (60 min, 1 km, 1 observer, 9 am, mid-tide). Fit a line to log(index): **annual % change** = 100 × (e^slope − 1). Repeat 200 times, resampling observers, for a 95% interval | Sanderling yearly index with its band and the fitted line |

Filters on slide 9, one phrase each:

| Filter | Why |
|---|---|
| Inside the study box, year ≥ start year | Study area and period |
| Complete checklist (all species reported) | Only complete checklists can show absence |
| Stationary or Traveling protocol | The two protocols the eBird best-practices guide keeps |
| Duration, observer count and start time recorded | Needed as covariates |
| One copy per shared checklist | Shared checklists duplicate the same birds |
| Unapproved record | Neither a detection nor an absence, so that checklist is dropped for that species only |

## Part 5. Results and reliability (slides 15–18)

| # | Slide | Key points | Visual |
|---|---|---|---|
| 15 | RQ1: 14 species | Same pipeline, one settings profile per species. 4 of 14 changed: Dunlin −22.0, Sanderling −7.9, cormorant +7.9, Osprey +10.6% per year | Forest plot, the 4 highlighted |
| 16 | RQ3: naive counts mislead | Raw totals make 13 of 14 species look like they increase; after correction 9 of those 13 are within ±4% of zero | Slope chart, naive vs corrected |
| 17 | RQ2: is it real? | 4 significant where 0.7 expected by chance (P = 0.004); all survive false-discovery-rate control. 13 of 14 agree in direction with the Christmas Bird Count | Small table: species, our trend, CBC trend, agree |
| 18 | Why these results? | Candidate explanations, each needing a source: Sanderling matches declines across North America (Smith et al. 2023). Dunlin may be moving off the beaches rather than declining. Osprey and cormorant increases fit known recoveries. Present these as hypotheses | Sanderling and Dunlin yearly index with the CBC overlaid |

## Part 6. Northern comparison (slide 19)

| # | Slide | Key points | Visual |
|---|---|---|---|
| 19 | RQ4: the same birds further north | Tracking studies link Ontario birds to the Gulf coast for 5 species. Fall trends at three Ontario sites: Sanderling declines at Presqu'ile (−4.1%) and in a pooled Ontario shorebird survey (−12.0%). Supports RQ1 for Sanderling; mixed for others | Dot plot: species × site, Dauphin Island winter as reference |

## Part 7. Limits and close (slides 20–21)

| # | Slide | Key points | Visual |
|---|---|---|---|
| 20 | Limitations and next steps | The pipeline is good enough for these questions; two parts could improve. **Beach labels** come from location names and a 200 m shoreline rule; a hand-drawn beach polygon would be more exact. **Observer skill** is the average of log(1 + species per hour) on each observer's other checklists (needs 5 or more); a species-accumulation-curve measure would separate skill from site richness. Also: one site, 14 winters | Two short panels, current vs improved |
| 21 | Conclusions | Answer RQ1 to RQ4 in one line each | Four lines, with the RQ color tags |

## Terms to define on first use

Checklist, complete checklist, detection and non-detection (zero-filling), effort covariate, encounter rate, annual % change, 95% interval, observer bootstrap.

## Citations to collect

- The eBird best-practices guide: Strimas-Mackey et al., *Best Practices for Using eBird Data*
- Johnston et al. 2021, on analysing eBird data
- Smith et al. 2023, on shorebird declines
- A source for each explanation on slide 18
