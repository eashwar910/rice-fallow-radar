<div class="titlepage">
<img class="logo" src="figures/uon_logo.png" alt="University of Nottingham Malaysia">
<p class="module">COMP3025 &ndash; Individual Dissertation</p>
<p class="kind">Interim Report</p>
<p class="title">Forecasting When Each Field Can Be Sown: Transferable, Explainable Machine Learning on Satellite Time Series for India's Rice Fallows</p>
<table class="meta">
<tr><th>Student</th><td>Eashwar Siddha Satish Nath</td></tr>
<tr><th>Student ID</th><td>20717304</td></tr>
<tr><th>Supervisor</th><td>Dr Tissa Chandesa</td></tr>
<tr><th>School</th><td>School of Computer and Mathematical Sciences, University of Nottingham Malaysia</td></tr>
</table>
<p class="date">Date of submission: 3 December 2026</p>
</div>

## Abstract

About 11.65 million hectares of India's monsoon rice land lies idle through the dry season, although much of it could grow a pulse (a legume crop such as lentil) on the soil moisture the rice leaves behind. Whether it can depends on a short window for each field, which opens when the field is harvested and workable and closes when the soil dries. No existing system forecasts this window field by field before harvest.

The project treats the problem as four machine-learning tasks: forecasting a date from irregular satellite time series with calibrated uncertainty; transferring that forecaster from a labelled region to an unlabelled one; using explainability to diagnose why transfer fails; and learning from positive and unlabelled examples. This report covers the first two tasks and most of the third, which together form the primary objective.

A per-field pipeline now covers 292,060 fields in two districts of Odisha, eastern India. A 153-field harvest-date test set was hand-labelled under a written protocol, and the evaluation protocol was frozen as a git tag before any target-region model was scored. On the SICKLE dataset from Tamil Nadu, south-east India, a LightGBM forecaster with temporal pooling reaches 6.32 days mean absolute error (MAE) against 12.0 days for a seasonal-mean baseline, with 92.3% coverage from 90% conformal intervals; an ablation shows this skill comes from the crop calendar, and the report explains why. Transferred to Odisha unchanged, the model forecasts about three weeks late (20.6 days MAE at a 7-day lead). Faithfulness-tested SHAP attributions place the failure on a single feature, the season clock. A model adapted with 61 Odisha labels reaches 4.9 days at a 7-day lead with 90.3% coverage after recalibration.


<!-- TOC -->

## 1. Introduction

### 1.1 Problem and motivation

India has two main cropping seasons: *kharif*, the monsoon season (June–November), and *rabi*, the dry winter season (November–March). About 11.65 million hectares of kharif rice land, roughly 29% of it, is left fallow (unplanted) through rabi, mostly in the eastern states (Behera et al., 2020; Kumar et al., 2019). These idle fields are called *rice fallows*. Fallowing has a measurable human cost: in the Eastern Gangetic Plains (the river plains of eastern India, Nepal and Bangladesh) it raised the probability of household food insecurity by 15 percentage points (Narayanarao et al., 2026). Odisha, a coastal state in eastern India on the Bay of Bengal, alone holds 2.0–2.2 million hectares of rice fallow each year (Chandna & Mondal, 2020).

Much of this land could grow a winter *pulse* (an edible legume crop) such as lentil or black gram (a small black bean widely eaten in India as dal, a lentil stew) on the moisture left after rice, but that moisture declines quickly around harvest (Subrahmaniyan et al., 2023). Seed is either broadcast into the standing rice just before harvest (*relay sowing*) or placed into unploughed soil just after it (*zero-till sowing*). Relay-sown lentil has yielded as well as or better than lentil sown after harvest (Malik et al., 2016).

Each field's opportunity therefore has two edges. It opens when the field is harvested and workable, which waterlogged coastal lowlands often are not. It closes when the soil becomes too dry, which happens fastest on uplands (A. Srivastava et al., 2025).

Current practice cannot see these windows. Odisha used satellite maps to place pulse and oilseed demonstrations on about 450,000 hectares in 2024–25, but it targets seed by administrative *block* (a sub-district unit spanning dozens of villages) (A. Srivastava et al., 2025). Research maps fallows after the season has ended (Chandna & Mondal, 2020). Nothing tells an *extension officer* (a government agricultural adviser who works directly with farmers), before harvest, when a particular field's window will open or close.

The project's position is that producing this forecast per field is a machine-learning problem rather than an agronomic one. It requires:

- a forecaster that predicts a date from irregular, noisy satellite series with calibrated uncertainty;
- a way to move that forecaster from the one region where harvest labels exist (Tamil Nadu, a state in south-east India) to the region where it is needed (Odisha);
- explanations that can be shown to be faithful, and that can be used to diagnose why a transferred model fails;
- a ranking model that learns from fields known to have been sown, with no reliable negatives.

These four problems are the computer-science core of the project, and this report keeps them in front of the agronomy.

### 1.2 Structure of this report

Section 2 states the aim, objectives and research questions. Section 3 reviews related work. Section 4 describes the data actually obtained, including where it differs from what was assumed, and Section 5 the system design and leakage control. Sections 6 and 7 report the two components built so far: the harvest forecaster (M1) and its transfer to Odisha (M2). Section 8 summarises progress and evaluates it critically, Section 9 presents the revised plan, Section 10 covers professional and ethical issues, and Section 11 concludes.

## 2. Aims and Objectives

### 2.1 Aim

The aim, as submitted, is to develop and evaluate a transferable, explainable machine-learning system that forecasts when each field in two Odisha districts can be sown with a winter pulse. Table 1 restates the objectives. O1 is primary; O2 and O3 are extensions.

### 2.2 Objectives and research questions

**Table 1**
*Objectives, Research Questions and Status at the Interim Point*

| Objective | Research question | Status (1 Dec 2026) |
|---|---|---|
| O1 Forecast and transfer | RQ1: How accurately can harvest be forecast 7, 14 and 21 days ahead, and how much Tamil Nadu → Odisha transfer loss can pseudo-labelling and few-shot fine-tuning recover? | M1 complete on the development split; M2 complete, including the single locked-set evaluation; held-out SICKLE test ~11 Dec |
| O2 Window and ranking | RQ2a: Does the two-edged window match observed field state better than a fixed 1 Nov–15 Dec window? RQ2b: Does PU ranking find fields that later grew a winter crop better than soil-moisture classes? | Not started (planned Dec–Feb) |
| O3 System and evaluation | RQ3: Using only data available at each weekly issue date of 2026–27, how closely do alerts match what was observed? | Replay protocol frozen; data-availability rules implemented and tested; replay Feb–Mar |

## 3. Background and Related Work

### 3.1 Mapping rice fallows

Existing work on rice fallows is retrospective and does not learn from what farmers actually grew. Chandna and Mondal (2020) mapped Odisha's fallows from Sentinel-1 and Landsat-8 at 84–85% accuracy. A. K. Srivastava et al. (2023) mapped the fallows of Assam, a state in north-east India, at 92.6% accuracy and identified 0.88 million hectares as suitable by soil moisture. Suitability is still scored with fixed moisture classes (A. Srivastava et al., 2025) or with expert-weighted multi-criteria analysis checked only against district statistics (Singh et al., 2021). None of this work forecasts.

### 3.2 Forecasting crop events from satellite time series

Synthetic-aperture radar (SAR) suits monsoon rice because it sees through cloud, and its backscatter tracks the flooding and canopy growth of paddy (Singha et al., 2019; Torres et al., 2012). For classifying satellite image time series, temporal convolutional networks outperformed random forests and recurrent networks (Pelletier et al., 2019), but forecasting a future event is less studied.

The closest work is from irrigated Australian rice. Brinkhoff et al. (2025) forecast field grain moisture, and hence harvest date, from Sentinel-2 and weather with a root-mean-square error of about 6.5 days. Jha et al. (2025) predicted rice phenological stages from remote sensing and weather; both systems now run operationally (Brinkhoff et al., 2026). Mimić et al. (2025) used Sentinel-1 with an LSTM to detect and predict harvest for Serbian crops.

The SICKLE dataset (Sani et al., 2024) provides field-recorded harvest dates for smallholder rice in Tamil Nadu with multi-sensor imagery. Its benchmark task is estimating the date from a full season of imagery, not forecasting it. Its published harvest-date baselines (8.7 days MAE for a Sentinel-1 3-D U-Net) are therefore hindcasts: they see scenes after harvest and are validated on a split that leaks spatially (Section 4.3). They are an optimistic upper reference, not a target a 7–21-day forecaster must beat.

### 3.3 Cross-region transfer and uncertainty under shift

Models transferred across regions degrade, partly because crop calendars shift. TimeMatch estimates that temporal shift and uses it to pseudo-label the target region (Nyborg et al., 2022), building on the pseudo-labelling idea of Lee (2013). Climate-indicator correction raised cross-region crop-classification accuracy by over 11% (Wang et al., 2025). Both methods classify crop type rather than regress a date.

Conformalised quantile regression (CQR) produces prediction intervals with finite-sample coverage guarantees, provided calibration and test data are exchangeable (Romano et al., 2019). A change of region breaks exchangeability. Weighted conformal prediction can restore coverage under covariate shift (Tibshirani et al., 2019), but it needs a density ratio between domains that is hard to estimate for long time series, so this project recalibrates on a small set of target labels. Conformal guarantees are also marginal; Mondrian (group-conditional) conformal prediction calibrates within strata so coverage holds per group (Vovk, 2012).

### 3.4 Explainability as a diagnostic

SHAP (Lundberg & Lee, 2017) and integrated gradients (Sundararajan et al., 2017) attribute a prediction to its inputs; for tree ensembles, TreeSHAP computes exact Shapley values in polynomial time (Lundberg et al., 2020). Attributions are only useful if faithful to the model. Deletion (region-perturbation) tests check this by removing the top-ranked inputs first and measuring how far the output moves, compared with removing inputs at random (Samek et al., 2017). No study found so far uses these tools to diagnose transfer failure; Section 7.4 does.

### 3.5 Positive-unlabelled learning

Positive-unlabelled (PU) learning trains a classifier from confirmed positives and unlabelled data (Elkan & Noto, 2008). The non-negative risk estimator of Kiryo et al. (2017) stops flexible models from driving the estimated risk below zero; Bekker and Davis (2020) survey class-prior estimation; Desloires et al. (2022) applied PU learning to crop mapping. Here the assumption that labelled positives are a random sample of all positives is known to fail, because seed access, labour and irrigation decide which fields get sown (Narayanarao et al., 2026). This is Phase 4 work.

### 3.6 What has changed since the proposal

Four lessons from the project's own data now shape the argument:

1. **Calendar baselines are strong.** On SICKLE a calendar-only model beats every satellite feature set (Section 6), so remote sensing must be judged against the calendar, not against nothing.
2. **Optical can beat radar.** In Odisha, harvest leaves almost no Sentinel-1 signature at the available 12-day revisit, while Sentinel-2 shows it clearly (Section 7.3).
3. **Label noise limits what can be measured.** Interval-valued labels move measured coverage by about 10 percentage points (Section 5.3).
4. **The calendar shift is large and visible to attribution.** Source and target harvest calendars differ by about two months (Figure 2), and attribution locates the resulting failure in one feature (Section 7.4).

## 4. Data and Study Design

### 4.1 Study area

The two Odisha *districts* (an administrative unit below the state, comparable to a Malaysian district) were chosen to cover both edges of the sowing window (A. Srivastava et al., 2025):

- **Bolangir**, in the western uplands, where lack of irrigation keeps land fallow and the dry edge dominates;
- **Baleswar** (also spelled Balasore), on the coastal plain, where waterlogging delays sowing and the wet edge dominates.

The source region is the Cauvery delta in Tamil Nadu, the irrigated river delta of the Cauvery (Kaveri) river, where SICKLE was collected. Its main rice crop, called *samba*, is grown September–February under canal irrigation that is released on a fixed schedule. That scheduling turns out to matter a great deal (Section 6.4). Figure 2 shows the consequence: Odisha harvests in November–December, Tamil Nadu in January–March.

![Figure 1](figures/fig1_study_area.png)

**Figure 1.** *The two study districts. Green: the 292,060 registry fields (≥ 0.1 ha). Dots: the 153 hand-labelled fields, filled red if locked for final evaluation.*

![Figure 2](figures/fig2_harvest_calendars.png)

**Figure 2.** *Harvest dates in the source region (SICKLE, Sep–Feb season) and the target region (Odisha hand labels, 2025–26). The two calendars barely overlap.*

### 4.2 Feasibility checks before building

Phase 0 tested each data assumption in the proposal before any pipeline code was written (Table 2). Three results changed the plan: the Sentinel-1 revisit is 12 days rather than 6 since Sentinel-1B failed; NISAR soil moisture starts only in October 2025, so it can serve the 2026–27 replay but not training; and reducing coarse weather rasters once per field is 30 times more expensive than reducing them once per pixel and joining locally.

**Table 2**
*Phase 0 Feasibility Checks (6–17 November 2026)*

| Check | Result | Consequence |
|---|---|---|
| Sentinel-1 revisit over a 5 km Bolangir block | 20 scenes Jun 2025–Jan 2026 (one per ~12 d) | Features designed for irregular 12-day spacing |
| Earth Engine cost pilot (950 fields, one season) | S1 ≈ 3.2 ms per field-scene → ~10 compute-hours per season for both districts; CHIRPS per field ~300 h | Community tier (150 h/month) suffices; weather sampled per pixel, joined locally |
| Earth Engine export route | Batch export failed (service account has no Drive quota); `computeFeatures` pulled 19,000 rows in 364 s | Chunked, resumable direct pulls (D-017) |
| NISAR soil moisture | No data before Oct 2025; one granule: 36% of cells valid over Bolangir, uncertainty ~0.04 m³/m³ | Usable for M3 replay only; uncertainty must be propagated |
| FTW field polygons, visual check (12 cells) | Median polygon ~0.04 ha; 1 good, 4 usable, 2 usable/poor, 4 poor, 1 can't tell | Size floor of 0.1 ha (D-016) |
| Cropland filter, blind rating of 205 polygons | 194 real, 5 false, 6 unsure; WorldCover filter drops 4/5 false but 14 real | No filter; fraction kept as a column (D-020) |
| Open-SARice 2024 rice map on rated polygons | Rice on 65–71% of Baleswar fields, 19–23% of Bolangir; 0/5 false polygons | Reference check for the planned rice mask |
| AgriFieldNet labels | 214 Odisha chips, none in the study districts | Not usable for M1/M2 |
| Literature: rice establishment in Odisha | ~53% of rice is direct-seeded, not transplanted | Flood-based rice rules will miss rice, worst in Bolangir (D-021) |

The last row needs a domain explanation. Rice is usually *transplanted*: seedlings raised in a nursery are moved into a flooded field, which radar sees as a sharp drop in backscatter. In *direct seeding*, seed is sown straight into the field, often followed by *beushening* (cross-ploughing the young crop once rainwater ponds), which leaves a weaker flood signal.

### 4.3 SICKLE: what the release actually contains

The proposal described SICKLE as 388 Tamil Nadu plots with field-recorded harvest dates. A profiling script found a different picture:

- the release has 351 plots, of which 262 grew paddy;
- only 319 plot-seasons, from 131 plots in 2019–2020, carry an observed harvest date;
- another 588 dates are farmer-recalled "typical" dates (the same month and day every year, mostly month-ends), excluded from all training and evaluation (D-024);
- the official test split is empty, and plot coordinates are withheld;
- the official train/validation split leaks spatially: 137 of the 319 dated samples have a plot from the other split inside their 320 m image patch.

Because coordinates are withheld, conventional spatial blocking was impossible. Instead, plots that appear together in any shipped image patch were linked, and connected components became *neighbour groups* (Algorithm 1). This follows standard advice for spatially structured data (Roberts et al., 2017); its limitation is that it only captures neighbours within about 320 m.

```text
Algorithm 1  Neighbour groups from shared image patches (D-022)
Input : masks M_s for every SICKLE sample s (plot ids present in its 320 m patch)
Output: group id g(p) for every plot p
1  G ← empty undirected graph over all plot ids (labelled and unlabelled)
2  for each sample s:
3      for each pair (p, q) of plot ids in M_s: add edge (p, q) to G
4  g ← connected_components(G)
5  test_groups ← seeded draw of groups, balanced by season, ≈ 20% of samples
6  dev ← samples whose plot's group ∉ test_groups
7  folds ← StratifiedGroupKFold(dev, groups = g, strata = season, k = 5)
```

The result is 43 groups, the largest holding 9% of samples. Nine groups (64 samples) are locked as a final test set; the other 34 groups (255 samples) form the development split.

### 4.4 What the SICKLE sensors show at harvest

Before modelling, per-plot radar and optical series were extracted from SICKLE's image patches to check whether harvest is visible at all (Table 3).

**Table 3**
*Harvest Signal in SICKLE's Sensors (Development Split)*

| Measure | Sentinel-1 radar (VH) | Sentinel-2 optical (NDVI) |
|---|---|---|
| Median change across harvest | +0.51 dB drop | +0.121 drop |
| Share of samples where it drops | 60% | 75% |
| Monsoon season (May–Sep) only | −0.49 dB (rises; 42% drop) | −0.028 (37% drop) |
| Does the signal start before harvest? | No, only at harvest | Yes: 0.569 (21–30 d out) → 0.457 (7–14 d) → 0.384 after |
| Data loss | 14 of 319 samples lost to edge-clipped image patches | 51.7% of scenes fully clouded, yet every sample keeps ≥ 10 clear scenes |

Two lessons followed. Optical decline begins before harvest, so Sentinel-2 is forecast signal and not only detection signal. And harvest in the monsoon season is hidden from both sensors, because monsoon harvests leave a wet field. One data trap was also found: where two Sentinel-2 tiles overlap, the same acquisition ships twice, double-counting scenes for 121 of 305 samples; a de-duplication step keeps the less-clouded copy.

### 4.5 Field registry

The unit of analysis is the field polygon from Fields of The World (FTW; Kerner et al., 2025). Beyond the checks in Table 2, one finding reshaped the registry: **the FTW file stacks two years of predictions.** 41–53% of polygons ≥ 0.1 ha overlapped another, and every overlap was between the 2024 and 2025 layers, never within one. Only the 2025 layer is kept (D-026). This also means the earlier visual checks were made on a doubled map, so their verdict was pessimistic.

The final registry holds **292,060 fields** (Bolangir 159,005; Baleswar 133,055) covering 71,292 ha, with median areas of 0.16–0.17 ha. Each field has a stable identifier hashed from its geometry and a 5 km block identifier for spatial splitting. The cropland fraction was computed locally from cached raster windows in 11 seconds rather than about 550 Earth Engine requests, and matched the Earth Engine values within 0.01 for 91% of fields.

### 4.6 Odisha hand-labelled test set

There are no public harvest-date labels for kharif rice in the study districts, so a test set was made by hand under a protocol written before labelling began (`docs/LABELLING_PROTOCOL.md`). Visual interpretation of imagery is a standard way to build reference data in remote sensing (Olofsson et al., 2014).

- **Sample.** 200 fields from the 2025–26 season, drawn with a fixed seed across district × field-size tercile × 5 km block, plus 20 hidden repeats to measure self-agreement. A second stratum meant to enrich for kharif crops proved non-selective (88–94% of fields passed its rule), so the sample is treated as one near-uniform draw (D-025, amended).
- **Tool.** A purpose-built offline web page shows each field as a date-ordered strip of Sentinel-2 image chips beside its NDVI curve; one click marks the first harvested image. The first chip design was unusable: a 500 m window lost a 0.1 ha field in context, the colour stretch rendered standing rice almost black, and fields on a tile boundary came back half-white. A 200 m window, a brighter stretch and same-day mosaics fixed all three. 6,156 chips were generated.
- **Label.** Each label is an interval, from the last clear image showing green crop to the first showing a harvested field. Labelling took about six hours.

**Table 4**
*Outcome of Hand Labelling (2025–26 Season)*

| Quantity | Value |
|---|---|
| Fields labelled | 200 (plus 20 repeats) |
| Harvest interval found (`ok`) | 153 |
| Cannot tell / not rice / never green / not a field | 33 / 13 / 1 / 0 |
| Median interval width | 5 days (maximum 10) |
| Harvest midpoints span | 8 Nov 2025 – 9 Feb 2026 |
| Repeat agreement on status | 90% |
| Repeat disagreement in harvest midpoint | median 4 d, mean 8.8 d (6.1 d excluding one 49-day pair) |
| Rice yes/no tick, repeat agreement | 55% (prevalence only bounded: 40–82%) |
| Locked for final evaluation / free for development | 92 / 61 fields |

Three findings matter for every later result. The labeller is the main source of imprecision, so the honest floor on Odisha errors is about 6–9 days, not the 2.3-day half-width of a typical interval. Bolangir is harder to label (24 of the 33 "cannot tell" calls). The rice tick is unreliable, so a three-annotator re-tick is planned (D-029). Finally, the labelling standard drifted: the queue was in seeded random order, yet all 13 "not rice" calls fall in its first 57 rows, and both status disagreements in the repeat pairs are early "not rice" calls that became usable labels on the blind second pass. This is a property of the labeller, not of the fields, and it is a further reason for multiple annotators. The locked/free split was assigned from a seeded configuration before any model saw a label.

### 4.7 CSISA survey data

The Cereal Systems Initiative for South Asia (CSISA), an international research programme, published farmer surveys of rice practices for 2017 and 2018 (Ajay et al., 2021, 2022). The proposal set them aside, believing the 2018 survey truncated coordinates to about 1 km. Re-examination showed that belief was backwards: 2017 is the coarse year, while 2018 carries coordinates to three decimal places (about 110 m), stored in two columns with empty headers. All 185 Balasore farmers fall inside the Baleswar registry.

An external review had computed Odisha crop-calendar statistics from these files; the project reproduced it in code (Table 5) and found something it had missed.

**Table 5**
*CSISA Reproduction and Odisha Transplanting-Date Spread*

| Item | Result |
|---|---|
| External review's transplanting standard deviations (7 groups) | All reproduced to the decimal |
| Five discrepancies (row counts, village counts, variety strings, definitions) | All explained, e.g. 8,393 is the line count, 8,355 the record count |
| Balasore spread as reported | 12.68 d, driven by one field: transplanted 10 Feb, harvested 13 May |
| That field | *Boro* (summer, irrigated) rice, not kharif; excluded by rule |
| Balasore after exclusion | **5.7 d**, about half of SICKLE's 10.0 d |
| All Odisha districts, both years (n = 1,049) | 10.4 d, indistinguishable from SICKLE |
| Dominant Balasore variety | MTU 7029 (a widely grown Indian rice variety) on 124 of 185 fields, duration SD 5.6 d |
| Recall heaping on round dates | Absent in Balasore 2018 (≤ chance), so recall tolerance τ frozen as a sweep {0, 3, 5, 7, 10} d, headline τ = 7 |

CSISA now has two provisional roles (D-033): an Odisha crop-calendar prior, giving a zero-shot "Odisha-calendar" baseline of one harvest date per district, and an independent secondary test set of 118 Balasore survey cells. The files carry no licence, so only group-level statistics are reported and every CSISA result is marked provisional.

### 4.8 Satellite and weather inputs

**Table 6**
*Inputs Used So Far*

| Source | Use so far | Notes |
|---|---|---|
| Sentinel-1 GRD (Torres et al., 2012) | Per-field VV/VH series, both regions | SICKLE: shipped patches, 96% descending passes. Odisha: pulled via Earth Engine (Gorelick et al., 2017); Bolangir has one track, Baleswar three |
| Sentinel-2 L2A (Drusch et al., 2012) | NDVI/NDWI/MNDWI series; hand labels; harvest detector | SICKLE masked with SCL; Odisha with Cloud Score+ (a disclosed cross-domain difference) |
| CHIRPS (Funk et al., 2015) | Rainfall | SICKLE: per 110 km tile (D-027), as coordinates are withheld |
| ERA5-Land (Muñoz-Sabater et al., 2021) | Temperature, evaporation | As above |
| FTW (Kerner et al., 2025) | Field polygons | 2025 layer, ≥ 0.1 ha |
| NISAR, SMAP, AlphaEarth | Not yet used | Needed for M3/M4 (Section 9) |

## 5. System Design and Implementation

### 5.1 Pipeline

For any set of fields and any issue date (`as_of`, the date a forecast is made), the pipeline produces a feature table using only data that existed on that date (Figure 3). Heavy raster work runs in Google Earth Engine on the noncommercial tier, pulled as per-field tables with chunked, resumable `computeFeatures` calls. Modelling runs locally with Python 3.12, LightGBM (Ke et al., 2017), scikit-learn and SHAP. The environment is pinned with a `uv` lockfile; linting and 52 tests run on every push through GitHub Actions; study areas, label splits and model arm lists live in versioned configuration files.

![Figure 3](figures/fig3_pipeline.png)

**Figure 3.** *System pipeline. Solid boxes are built and evaluated; dashed boxes are planned.*

### 5.2 Leakage control, enforced in code

Leakage is the easiest way for a satellite forecasting study to produce results that are quietly too good. Every source has a publication lag, and the feature builder only reads observations that would have been published by `as_of` (Algorithm 2, Table 7).

```text
Algorithm 2  Leakage-safe feature building
Input : field ids F, issue date as_of, per-source series S_src, lag table LAG
Output: one feature row per field
1  if as_of ≥ 2026-06-01 and not replay_mode: raise error            ▷ D-019 cut-off
2  for each source src:
3      V_src ← { x ∈ S_src : x.date + LAG[src] ≤ as_of }              ▷ visible(...)
4  if season uses annual embeddings: year ← season_start_year − 1    ▷ AlphaEarth rule
5  for each field f ∈ F:
6      row_f ← calendar(f, as_of) ∪ summaries(V_src restricted to f, windows 30/45/60 d)
7  return rows   (never drop a row for missing sensor data; leave NaN)
```

**Table 7**
*Frozen Source-Lag Table (May Only Be Raised After the Freeze)*

| Source | Lag (days) | Source | Lag (days) |
|---|---|---|---|
| Sentinel-1 | 3 | ERA5-Land | 8 |
| Sentinel-2 | 5 | NISAR soil moisture | 14 |
| CHIRPS preliminary | 3 | SMAP | 3 |
| CHIRPS final | 25 days after month end | AlphaEarth year Y | from 1 July of Y+1 |

Five leakage checks run in CI. Each "poisons" an input the row must not see and asserts the row does not change:

1. features at `as_of` ignore every input dated after it, for S1, S2 and weather, after every issue date in turn;
2. training and test sets never share a sample or neighbour group, and locked sets load only when requested by name;
3. annual embeddings come only from the year before (AlphaEarth's year-Y embedding already contains year Y's winter crop);
4. a value is usable only after its publication lag, and any date on or after 1 June 2026 is refused outside replay mode;
5. any aggregation across issue dates reads only issue dates at or before the row's own.

Two implementation lessons are worth recording. First, the checks were originally **not running in CI at all**: they read SICKLE data, which is never committed, so on a fresh clone they skipped silently and CI stayed green. They were rewritten on synthetic data and *mutation-tested*: deliberately injecting a three-day weather leak, a six-day radar leak or an unsorted pooling step turns the suite red. Second, check 5 exists because it caught a real bug. The first implementation of temporal pooling (Section 6.3) added predictions in table order to dates in sorted order, so most pooled values belonged to the wrong issue date. The headline error moved by only tenths of a day; a synthetic test in which pooling had to be a no-op failed immediately.

### 5.3 The evaluation protocol and its freeze

The proposal committed to freezing the evaluation protocol on 30 November 2026, before any 2026–27 imagery could influence a model. It was frozen on 26 November as the git tag `protocol-v1` (D-035). It fixes the primary success criterion, the interval-scoring rules, the leakage checks, the secondary CSISA test set, the order of operations for M2, and the 2026–27 replay: 13 Tuesday issue dates from 3 November 2026 to 26 January 2027.

One rule needed measuring before it could be frozen: how to score a point forecast and an interval against an *interval-valued* label. SICKLE's exact dates were widened into synthetic intervals with the Odisha label-width distribution and the existing predictions rescored 200 times (Table 8).

**Table 8**
*Effect of the Scoring Rule on a Known Model (SICKLE, Calendar Model, 90% Interval)*

| Score | Exact labels | Intersection rule (draft) | Midpoint rule | Uniform-expected | Strict containment |
|---|---|---|---|---|---|
| MAE (days) | 6.32 | 4.74 (−1.58) | 6.58 (+0.26) | 6.73 (+0.41) | — |
| Coverage | 92.3% | 95.3% (+3.0) | 81.8% (−10.5) | 80.8% (−11.5) | 62.8% |

The drafted rule would have flattered MAE by 1.6 days, enough to decide the objective on its own. The frozen design scores error against the label midpoint (bias +0.1 to +0.3 days), scores coverage by intersection minus its measured three-point optimism, and reports both with a bracket containing the exact value. The wider lesson is that a ±2.5-day label moves the measured coverage of a 90% interval by about ten points, so a five-point coverage tolerance is testable only with explicit label-noise correction.

Two transfer choices were also registered before any Odisha score: Odisha kharif is mapped to SICKLE's September–February season, and Odisha radar features use descending passes only, since 96% of SICKLE's radar scenes are descending. **Disclosure:** CSISA's Odisha transplanting spreads (Table 5) were computed seven days before the freeze and pointed against one pre-registered prediction, which was kept unchanged (D-034).

## 6. Component 1 (M1): Harvest Forecaster on SICKLE

### 6.1 Task formulation

Every week, for every field not yet harvested, M1 predicts the number of days until harvest. Rows are built on a weekly grid of issue dates, and the proposal's 7/14/21-day horizons are scored as lead-time buckets (4–10, 11–17 and 18–24 days); building rows at exactly "harvest minus *h*" would have made the target a constant. M1 assumes the field is still standing; deciding that is the harvest detector's job.

The development table has 2,745 rows from 305 samples. Every confidence interval is a 95% bootstrap over neighbour groups, not rows (Efron & Tibshirani, 1993), because rows from one plot are not independent.

### 6.2 Baselines and a negative result

The two baselines promised in the proposal came first. The **seasonal mean** (average harvest date per season) scores **12.0 days** MAE [9.9, 14.3]. The **radar phenology rule** (harvest at a fixed lag after the VH backscatter peak) scores **17.1 days** [16.1, 18.2] and *loses* to the calendar. The reason is informative: the Cauvery delta grows two or three crops a year, so searched over 120 days the highest VH value is often the *previous* crop's canopy (31.8 days); restricting the search to 45 days helps, but not enough.

LightGBM, a gradient-boosted decision-tree library that handles missing values natively and trains quickly on small tabular data, was then trained as a seven-arm feature-set ablation: identical rows, identical folds, hyperparameters tuned in an inner three-fold loop inside each outer training fold.

**Table 9**
*M1 Feature-Set Ablation (SICKLE Development Split, Out-of-Fold MAE in Days)*

| Arm | Features | MAE [95% CI] |
|---|---|---|
| Calendar + plot size + season ("base") | 5 | **7.41** [5.67, 9.26] |
| base + Sentinel-1 | 31 | 7.58 [6.33, 8.93] |
| base + Sentinel-1 + weather | 43 | 7.65 [6.31, 8.98] |
| base + Sentinel-2 + weather | 32 | 8.23 [6.94, 9.58] |
| All | 58 | 7.85 [6.45, 9.21] |
| Sentinel-1 only (no calendar) | 26 | 10.43 [9.19, 11.85] |
| Sensors only: S1 + S2 + weather (no calendar) | 53 | 7.86 [6.56, 9.18] |
| Seasonal mean (baseline) | — | 11.99 [9.87, 14.29] |
| VH-peak rule (baseline) | — | 17.15 [16.12, 18.22] |

A correlation screen before training had already hinted at this: the cumulative heat sum since season start (ρ = 0.75 with lead) and days since season start (0.64) dwarfed every sensor feature, and among optical features only *changes* in NDVI correlated with lead (|ρ| ≈ 0.3–0.37), not absolute greenness, which varies by plot and variety. Every arm beats the seasonal mean by about 4.6 days, but the best arm contains **no satellite data**, and no arm that adds satellite data separates from it. The sensors are not uninformative: with no calendar at all they reach 7.86 days, statistically indistinguishable from the calendar's 7.41. Two independent information sources reach the same accuracy, and combining them adds nothing. The calendar-only arm is the control that makes this interpretable; without it, "58 features score 7.85 days against a 12.0-day baseline" would have read as evidence that remote sensing works.

Figure 4 shows the same comparison with confidence intervals: every interval overlaps the calendar's, and pooling (Section 6.3) shifts every arm left by a similar amount.

![Figure 4](figures/fig_m1_ablation.png)

**Figure 4.** *M1 feature-set ablation on the SICKLE development split, all leads, with 95% group-bootstrap intervals. Orange: single-date model; blue: with temporal pooling; grey: non-learned baselines. Dotted line: the proposal's 7-day target.*

### 6.3 Improving the point model

The follow-up work asked why the null occurs before trying to beat it (Table 10).

**Table 10**
*Follow-Up Experiments on the M1 Point Model (Development Split)*

| Experiment | Result | Verdict |
|---|---|---|
| Boruta shadow-feature selection (Kursa & Rudnicki, 2010), nested | 7.74 d vs 7.31 d for base-5 (fixed parameters) | Loses |
| Simulated annealing, nested | 7.82 d | Loses |
| Greedy forward selection, nested | 8.18 d, significantly worse (+0.87 [+0.39, +1.48]) | Loses |
| "Leaky" searches allowed to see all development rows | 6.73 / 6.77 d vs 6.27 d for base-5 + pooling | Even cheating cannot beat the calendar |
| Boruta survival by block | Weather 10/12, S1 11/26, S2 5/15; 22 of 53 features no better than their own permutation | Optical block survives worst |
| Each feature added singly to base | 16/53 improve; 1 significant (radar revisit counter, −0.22 d); 14 significantly worse | No crop-state feature helps |
| Drop incidence angle and pixel-count features from the S1 arm (they ranked above every crop feature by gain) | +0.67 d worse | Kept |
| Widen maximum lead from 57 to 120 days | base 7.31 → 9.17 d | Rejected |
| Drop plot area | Better in every subset; the six best base subsets all exclude it | Dropped (D-030) |
| Temporal pooling (Algorithm 3) | −0.7 to −1.0 d for every feature set | Adopted (D-030) |

Boruta compares each feature with a randomly shuffled copy of itself (a "shadow") and keeps only features that beat their shadows; simulated annealing searches subsets by accepting occasional worse moves to escape local optima; greedy selection adds the best feature one at a time. All three were nested inside the outer folds so the selection never saw test rows. Boruta confirmed 26 features as carrying real signal, yet feeding exactly those 26 made the model 0.43 days worse than feeding five. This is a useful methods point: *relevance is not utility*. Association with the target does not mean a feature improves generalisation once the clock already explains the target.

What did help was pooling. Each field receives about nine weekly forecasts, and the original model predicted each independently, discarding eight estimates of the same quantity. Algorithm 3 converts each forecast into an implied harvest date and averages over issue dates up to `as_of`.

```text
Algorithm 3  Temporal pooling of weekly forecasts (D-030)
Input : rows (field f, issue date t, predicted lead ŷ_{f,t}), sorted by (f, t)
Output: pooled lead ŷ*_{f,t}, accumulation count n_acc
1  for each field f:
2      for each issue date t of f, in ascending order:
3          D_{f,t} ← t + ŷ_{f,t}                      ▷ implied harvest date
4          D*_{f,t} ← mean{ D_{f,u} : u ≤ t }         ▷ never reads a later issue date
5          ŷ*_{f,t} ← D*_{f,t} − t ;  n_acc ← |{u ≤ t}|
```

**Table 11**
*Pooling Variants (Calendar Model, Fixed Hyperparameters, MAE in Days)*

| Variant | MAE | Variant | MAE |
|---|---|---|---|
| Expanding (equal-weight) mean | **6.27** | Expanding median | 6.57 |
| Exponential weighting, half-life 8 | 6.37 | Shrink towards season mean | 7.04 |
| Trimmed mean | 6.41 | No pooling | 7.31 |

Equal weighting beat every recency weighting, which is further evidence that the signal is the calendar rather than a ripening crop: older estimates are as good as recent ones. Pooling is an identity at one estimate and slightly harmful at two, and pays only from three onwards (6.20 / 5.89 / 6.09 days at 3 / 4 / 5+ estimates), so the forecaster is weakest in its first fortnight on a field.

The resulting point model (D-030) uses four calendar features (days since season start, day-of-year sine and cosine, and season) plus pooling. It scores **6.32 days [4.97, 7.99]**, and **6.16 / 6.16 / 6.08 days at the 7/14/21-day horizons** (Figure 5), meeting the proposal's target of 7 days or less at all three. About 0.2 days of this is optimistic, because the pooling rule and the area drop were chosen on development data without nesting. The model's inputs contain no Earth observation: the satellite still decides *which* fields are asked about and *when* the question expires (field boundaries, rice mask, whether the field is still standing), but it does not answer "how many days are left".

![Figure 5](figures/fig4_m1_horizons.png)

**Figure 5.** *M1 error by forecast horizon on the SICKLE development split, with 95% group-bootstrap intervals. Pooling helps every feature set; the calendar-only model with pooling is best.*

### 6.4 Why the satellite cannot help in the Cauvery delta

Two analyses explain the null and turn it into a testable prediction.

**The labels collapse onto shared dates.** 58.5% of development rows belong to plots whose exact harvest date is shared with at least two other plots; farmers appear to report a village-level date. These clusters span an average of 3.4 neighbour groups, so grouped folds do not contain them, and a model can learn "the samba harvest is 8 February" and carry it to a held-out group. Split on this property and the null separates into opposite effects: on shared-date plots the calendar scores 4.9 days and every sensor arm is significantly worse (+1.2 to +1.8 days); on unique-date plots the sensors help before pooling (base + S1 improves by 1.44 days [0.22, 2.27]). Compared like for like after pooling, the unique-date gain shrinks to 0.90 days [−0.14, 1.76] and is no longer significant, a correction made during the freeze. The split conditions on the label, so it is a diagnostic of label quality, never an operational selector.

**Harvest is set by planting decisions the satellite cannot see** (Table 12). SICKLE's survey table records variety and transplanting date, neither of which was in the feature table.

**Table 12**
*What Determines Harvest Date in SICKLE*

| Model | MAE (days) |
|---|---|
| Transplanting date + median duration per season and variety (a rule) | 6.39 |
| LightGBM given transplanting date and variety | 4.60 |
| Learned transplanting-date detector from radar/optical curves | 6.03 (loses to the season median, 5.94) |
| Three-class duration classifier from imagery | 79.7% accuracy vs 63.5% majority; end-to-end gain 0.00 d |
| A *perfect* three-class duration classifier | gain of only 0.52 d |

Transplanting dates in the delta vary with a standard deviation of only 10.0 days because irrigation is centrally scheduled, so there is little timing variation for a satellite to see. The conclusion is recorded in D-031: harvest date in the Cauvery delta is determined by variety and transplanting date, neither observable from orbit and neither varying much there. This yields a falsifiable prediction for Odisha, which is *rainfed* (watered by rain alone, without irrigation), so the monsoon should spread transplanting by weeks. The protocol pre-registered that **Odisha's transplanting-date spread would be materially larger than SICKLE's 10 days**, with a falsification line at 15 days, measured before any Odisha harvest model was tuned.

### 6.5 Calibrated intervals

M1 publishes 90% intervals using CQR (Romano et al., 2019). The intuition: fit models for the 5th and 95th percentiles, measure on held-out data how often they miss, and widen or narrow both bounds by the amount needed to hit 90% on that held-out set. Pooling creates a problem for conformal calibration: a forecast averaging one estimate and one averaging nine have different error distributions, so they are not exchangeable. The conformal offset is therefore calibrated separately per accumulation stratum, a Mondrian design (Algorithm 4; Vovk, 2012; D-032).

```text
Algorithm 4  Mondrian conformalised quantile regression (D-032)
Input : outer training fold T, test rows X, target level 1 − α = 0.9
Output: interval [lo(x), hi(x)] for each x ∈ X
1  split T by neighbour group into proper-training P and calibration C   ▷ group-disjoint
2  fit LightGBM quantile models q_0.05, q_0.95 on P ; pool their bounds (Alg. 3)
3  for each stratum k ∈ {n_acc 1–2, 3–4, 5+}:
4      E_k ← { max(q_0.05(x) − y, y − q_0.95(x)) : (x, y) ∈ C, stratum(x) = k }
5      Q_k ← ⌈(|E_k| + 1)(1 − α)⌉-th smallest value of E_k
6  for each x ∈ X with stratum k:  lo ← q_0.05(x) − Q_k ;  hi ← q_0.95(x) + Q_k
7      if lo > hi: lo ← hi ← (lo + hi) / 2                ▷ 0.4% of rows were crossed
```

**Table 13**
*M1 Interval Variants (SICKLE Development Split, 90% Target)*

| Variant | Coverage [95% CI] | Mean width |
|---|---|---|
| Unpooled + single offset | 91.2% [87, 95] | 39.0 d |
| Pooled + single offset | 97.2% [94, 100] | 31.6 d |
| **Pooled + offset per accumulation stratum** | **92.3% [89, 96]** | **24.8 d** |
| Coverage at 7-day horizon (stratified variant) | 86.3% [81, 92] | — |
| Oracle fixed-width interval for 90% | — | 30.3 d |

Stratified calibration brings coverage back towards nominal and makes the interval 21% narrower. Two failures are reported rather than tuned away. Coverage at the 7-day horizon is 86.3%, and both seasons sit near 84%: with 33 neighbour groups there is not enough calibration data to condition on lead, season and accumulation at once. And because pooling averages the interval *bounds*, intervals do not narrow as evidence accumulates; pooling only the point forecast is the planned fix.

More importantly, **the width is a property of the task, not the method.** The 90th percentile of absolute error is 15.3 days, and an oracle fixed-width interval would need 30.3 days, so CQR is already 18% narrower than that oracle. A 25-day interval is wider than the sowing window it is meant to inform, so M3 should consume the forecast distribution, not just its point. Coverage is reported as measured, not guaranteed: rows cluster about nine per field, so the effective calibration size is fields, not rows.

![Figure 6](figures/fig_m1_calibration.png)

**Figure 6.** *M1 interval variants by horizon: (a) coverage of the 90% interval with 95% bootstrap CIs, shaded ±5-point tolerance; (b) mean width. Per-stratum calibration is the only variant that is both near nominal and narrowest; its 7-day coverage is the visible shortfall.*

## 7. Component 2 (M2): Transfer from Tamil Nadu to Odisha

### 7.1 Testing the pre-registered prediction

Following the frozen order of operations, the first M2 step measured the spread of transplanting-flood dates across 2,000 sampled registry fields per district (Algorithm 5).

```text
Algorithm 5  Transplanting-flood detector for the D-031 test
Input : descending Sentinel-1 VH series v(t) for a field, June–September 2025
Output: flood date, or none
1  t* ← argmin_t v(t)
2  if v(t*) ≥ −20 dB: return none                          ▷ not flooded
3  if max{ v(t) : t* < t ≤ t* + 60 d } − v(t*) < 3 dB: return none   ▷ no crop rise after
4  return t*
Statistic: robust SD = 1.4826 × median absolute deviation of flood season-day
```

The spread is summarised with a robust standard deviation (scaled median absolute deviation), which ignores the few fields whose detected flood is far from the rest. **Result: the pooled robust standard deviation is 20.8 days** (n = 2,739 detected fields), above the 15-day falsification line and twice SICKLE's 10.0 days. **The prediction holds** under every sensitivity setting (Table 14).

**Table 14**
*Odisha Transplanting-Flood Spread (Robust SD in Days; SICKLE = 10.0)*

| Flood threshold | Pooled | Baleswar | Bolangir | Fields detected (of 4,000) |
|---|---|---|---|---|
| −18 dB | 32.6 | 17.8 | 35.6 | 3,246 |
| **−20 dB (frozen)** | **20.8** | **17.8** | **35.6** | **2,739** |
| −22 dB | 17.8 | 17.8 | 35.6 | 2,024 |
| −20 dB, all passes | 20.8 | 17.8 | 35.6 | 2,816 |

Two artefacts are disclosed alongside it. The 12-day single-track revisit quantises the robust statistic (note the repeated 17.8). And 31% of Bolangir's detections fall on the first acquisition, on dry pre-monsoon soil; dropping them leaves the pooled spread at 19.3 days, so the verdict does not depend on the artefact. CSISA reports a much smaller spread for Baleswar (5.7 days), but the two measure different things: farmer-recalled dates on transplanted fields in 36 villages in 2018, against radar-observed floods across the registry in 2025.

### 7.2 Zero-shot transfer and where it fails

Zero-shot arms (trained on SICKLE only, applied to Odisha unchanged) were developed on the free 40% of Odisha labels (61 fields, 499 forecast rows) and scored by midpoint MAE (Table 15).

**Table 15**
*Zero-Shot Arms on the Free 40% (Development; Midpoint MAE in Days, SICKLE's Own MAE in Brackets)*

| Arm | Uses the clock | 7 d | 14 d | 21 d | All leads | Bias at last issue |
|---|---|---|---|---|---|---|
| Calendar-4 (zero-shot M1) | Yes | 21.2 (6.2) | 18.0 (6.2) | 14.7 (6.1) | 10.2 | +21.7 d |
| base + S1 | Yes | 21.5 (6.3) | 18.3 (6.4) | 15.0 (6.6) | 10.5 | +22.1 d |
| base + S1 + S2 | Yes | 19.6 | 16.1 | 12.6 | 9.1 | +19.8 d |
| S1 only | No | 10.3 (6.7) | 12.7 (7.0) | 15.3 (7.4) | 20.3 | −8.6 d |
| S1 + S2 | No | **7.3** | **8.7** | 10.7 | 15.6 | −4.2 d |
| VH-peak rule | No | **7.0** (19.4) | **8.1** (14.6) | **9.8** (13.4) | 14.4 | −3.4 d |
| Odisha calendar (CSISA) | District date | 14.4 | 14.4 | 14.4 | 14.4 | — |
| Seasonal mean (SICKLE) | — | 64.2 | 64.2 | 64.2 | 64.3 | — |

Four things stand out. The SICKLE seasonal mean misses by 64 days: that is the size of the calendar shift (Figure 2). The calendar model's all-lead score of 10.2 days flatters it, because at the proposal's horizons it forecasts about three weeks late for every field and loses to a single CSISA district date. Coverage of its interval falls to 78.6%, and to 13% at seven days, because the interval keeps its SICKLE width while its centre moves three weeks late. Finally, mapping Odisha to other SICKLE seasons (a recorded sensitivity, never selected) gives 13.7–36.3 days.

The most informative result came from taking the clock away. Every arm that includes days-since-season-start forecasts about three weeks late, whether or not it also sees radar; arms without the clock have a bias of only −3 to −4 days. The radar peak rule, worst on SICKLE, is best in Odisha. Where planting is scheduled, the calendar wins; where the monsoon spreads it, the canopy curve does. This is D-031 confirmed from the model side. Section 7.4 shows why adding radar to the calendar model changes nothing: trained where the clock predicts harvest almost perfectly, the trees learned to ignore the sensors whenever the clock is present.

### 7.3 Adaptation

Four adaptation methods were developed on the free 40%, and the arm list was frozen as the git tag `m2-arms-frozen` before the locked 60% was read (D-036).

**Pseudo-labelling.** The proposal specified a *radar* harvest detector to generate pseudo-labels for unlabelled fields. On the free hand labels, every radar variant missed by 25–37 days, because Odisha VH barely changes at harvest at the available revisit (Table 16). An optical rule on Sentinel-2 NDVI (Algorithm 6), with its threshold selected by a rule written before scoring, reached 8.0 days and dated 98% of fields. It produced pseudo-labels for 579 unlabelled flooded fields outside every labelled block. This is a documented deviation from the proposal, and it introduces a circularity discussed in Section 8.3.

```text
Algorithm 6  Optical harvest detector (pseudo-labels)
Input : clear-scene NDVI n(t) for a field (max per date over overlapping tiles), fraction φ
Output: harvest interval [last green, first brown], or none
1  s(t) ← 3-scene rolling median of n(t)                     ▷ one cloudy scene cannot fake a harvest
2  t_p ← argmax s(t) ;  P ← s(t_p) ;  F ← min{ s(t) : t ≥ t_p }
3  if P − F < 0.2: return none                               ▷ no crop to harvest
4  θ ← F + φ · (P − F)                                       ▷ φ = 0.4, chosen on free labels
5  t_b ← first scene after t_p with n(t_b) ≤ θ and n(next scene) ≤ θ
6  t_g ← clear scene before t_b
7  if no t_b or t_b − t_g > 30 d: return none
8  return [t_g, t_b]
```

**Table 16**
*Harvest Detectors on the Free 40% (Midpoint MAE in Days)*

| Detector | Setting | Fields dated | MAE [95% CI] |
|---|---|---|---|
| Radar VH drop | 1 / 2 / 3 / 4 dB | 98 / 98 / 95 / 80% | 26.5 / 25.5 / 28.9 / 37.0 |
| Optical NDVI crossing | φ = 0.3 / **0.4** / 0.5 / 0.6 | 98% | 8.8 / **8.0** [6.0, 10.2] / 9.4 / 13.4 |
| Radar + optical fused | φ = 0.4, any dB | 100% | 8.2 |

**Temporal-shift estimation.** In the spirit of TimeMatch (Nyborg et al., 2022), the calendar shift was estimated per district by aligning median flood dates with SICKLE's transplanting dates: −71 days for Baleswar and −85 for Bolangir. An independent alignment of harvest dates gave −79 and −78 days, so the offset is well identified.

**Phenological clock.** A clock counting days since the detected flood, rather than since a fixed season start, was also tried. It did not transfer better (10.0 days at the 7-day horizon against 7.7 for the no-clock arm), because on SICKLE a flood is found within 15 days of the recorded transplanting on only 52% of samples.

**Few-shot fine-tuning and recalibration.** SICKLE rows plus the free Odisha hand labels (weighted ×3, a fixed choice), with Odisha rows given their own season category. All adapted arms are recalibrated with Mondrian split conformal on Odisha labels.

**Table 17**
*M2 Results on the Locked 60% (92 Fields, 81 Blocks, 757 Rows), Scored Once. Midpoint MAE in Days; Coverage After Odisha Recalibration, 90% Target*

| Arm | Trained on | 7 d | 14 d | 21 d | All leads | Coverage (width) |
|---|---|---|---|---|---|---|
| Zero-shot M1 (calendar) | SICKLE | 20.6 | 17.6 | 14.2 | 10.0 | 81.5% before → 96.3% after (23.8 d) |
| Zero-shot S1+S2 (no clock) | SICKLE | 7.7 | 9.4 | 11.5 | 16.3 | 96.2% (28.4 d) |
| Zero-shot phenological clock | SICKLE | 10.0 | 12.1 | 14.3 | 18.7 | 95.8% (29.6 d) |
| Shifted clock, base+S1+S2 | SICKLE, shifted | 9.3 | 10.3 | 11.4 | 13.1 | 92.0% (29.6 d) |
| Pseudo-labels, base+S1+S2 | SICKLE + 579 pseudo | 7.1 | 7.8 | 8.3 | 9.2 | 86.6% (27.0 d) |
| **Few-shot S1+S2 (pre-registered headline)** | SICKLE + free hand labels | **4.9** | **5.8** | **6.9** | 9.3 | **90.3% [87, 93]** (31.6 d) |
| Few-shot base+S1+S2 | SICKLE + free hand labels | 5.5 | 6.0 | 6.3 | **6.6** | 91.5% (23.6 d) |
| Pseudo + few-shot, base+S1+S2 | SICKLE + pseudo + hand | 6.9 | 7.5 | 7.9 | 8.2 | 88.7% (27.0 d) |
| In-region only, base+S1+S2 | Free hand labels only | 5.4 | 5.9 | 6.3 | 6.8 | 91.3% (25.4 d) |
| Odisha calendar (CSISA) | One date per district | 13.0 | 13.0 | 13.0 | 12.9 | 71.2% (30.5 d) |
| VH-peak rule | SICKLE lag | 6.2 | 7.6 | 9.6 | 14.3 | — |

At the 7-day horizon, the headline arm improves on zero-shot M1 by **15.7 days [14.2, 17.0]** (paired block bootstrap) and on the Odisha-calendar arm by 8.1 days [5.9, 10.3]. Against SICKLE's own error under the same scoring, the transfer gap is fully recovered at every horizon (Figure 7); the headline arm's 95% interval is clear of every other arm's at 7 days, and of every arm except pseudo-labels at 14 and 21 days (non-overlap is a conservative check; the paired bootstrap above is the proper test). Development numbers replicated on the locked set to within about a day throughout.

![Figure 7](figures/fig5_m2_horizons.png)

**Figure 7.** *M2 error by horizon on the locked 60%, with 95% block-bootstrap intervals. The dotted line is the headline model's error on Tamil Nadu under the same scoring; the few-shot arm falls below it.*

Four findings follow.

1. **O1's coverage criterion is met only after recalibration** (Figure 8). The SICKLE-calibrated interval covers 81.5% in Odisha (23% at the 7-day horizon); the recalibrated adapted arms sit at 90.3–91.5%. As the proposal anticipated (Tibshirani et al., 2019), conformal coverage does not survive a regional shift on its own. Recalibration over-corrects zero-shot M1 to 96.3% because it widens an interval whose centre is still wrong.
2. **Hand labels do the work.** Few-shot and in-region-only arms are within 0.2 days of each other, so once 61 Odisha fields are available the SICKLE rows add almost nothing. Without any hand labels, pseudo-labels recover most of the 7-day gap (20.6 → 7.1 days); added *on top of* hand labels, they make things worse (6.6 → 8.2 days all leads).
3. **A single calendar shift helps at short leads and hurts at long ones.** One offset per district cannot fix a district whose planting is spread by the monsoon, which is the 20.8-day spread of Section 7.1.
4. **Bolangir stays harder.** The headline arm's all-lead MAE is 11.4 days in Bolangir against 7.5 in Baleswar. Bolangir is seen by a single radar track against Baleswar's three, has the most direct-seeded rice, and was the harder district to hand-label. The arm that also learns an Odisha clock (few-shot base+S1+S2) evens this out at 6.6 days in each.

![Figure 8](figures/fig6_m2_coverage.png)

**Figure 8.** *Coverage of the 90% interval on the locked 60%, before and after Odisha recalibration. The shaded band is the proposal's ±5-point tolerance.*

Figure 9 shows the per-row forecasts behind these numbers. Zero-shot M1 forecasts late by about 20 days at short leads (the clock bias of Section 7.2). The few-shot arm removes that bias but forecasts *early*, increasingly so with lead: mean signed error −3.2 days at 0–10 days out, −5.2 at 11–24, −8.3 at 25–40 and −13.5 at 41–60. M1 on SICKLE shows the same shape, more weakly (+0.2 to −6.3 days), so part of the pattern is regression towards the training-set mean lead. This is a residual bias M3 should absorb; it is not visible in the MAE tables.

![Figure 9](figures/fig_pred_obs.png)

**Figure 9.** *Forecast vs observed days to harvest. (a) M1 (Calendar-4 + pooling) on SICKLE; observed leads are weekly, hence the columns. (b) Zero-shot M1 and few-shot S1+S2 on the locked Odisha 60%, against the label midpoint. Dotted: perfect forecast.*

On the CSISA Balasore 2018 secondary set (118 cells, 35 villages, τ = 7 days), the few-shot base+S1+S2 arm scores 4.6 / 5.5 / 6.5 days at 7/14/21 days, against 20.6 / 18.2 / 15.3 for zero-shot M1. The Odisha-calendar arm scores 4.4 days there, but it is in-sample (built from this survey). Coverage on this set is saturated by the wide labels, so it tests error, not calibration.

### 7.4 Explainability: locating the failure

The proposal promised attributions that are tested for faithfulness and then used to explain *why* transfer fails. TreeSHAP (Lundberg et al., 2020) was run on the zero-shot base+S1+S2 model, on SICKLE rows and on the free Odisha rows; faithfulness was checked with a deletion test (Algorithm 7).

```text
Algorithm 7  Deletion test for attribution faithfulness (Samek et al., 2017)
Input : model m, rows X, SHAP values Φ, background value b_j per feature, K = 10, R random repeats
Output: SHAP-order and random-order curves; their areas (AOPC)
1  for k = 1 … K:
2      X_S ← X with, in each row, its k largest-|Φ| features set to b_j
3      shap_k ← mean |m(X_S) − m(X)|
4      rand_k ← mean over R draws of mean |m(X_R) − m(X)|,
5               X_R = X with k randomly chosen features per row set to b_j
6  AOPC_shap ← mean_k shap_k ;  AOPC_rand ← mean_k rand_k
   Faithful if AOPC_shap ≫ AOPC_rand
```

**Table 18**
*Explainability Diagnosis (Zero-Shot base+S1+S2, Free 40% and SICKLE Development Rows)*

| Test | Tamil Nadu (SICKLE) | Odisha |
|---|---|---|
| Calendar block's share of total \|SHAP\| | 58% | 73% |
| Rows where the season clock is the top feature | — | 491 of 499 |
| Signed SHAP of the clock at 7 days | −12.1 d | **+17.0 d** |
| Deletion test, AOPC (SHAP order vs random) | 15.1 vs 3.3 | 19.7 vs 4.5 |
| Delete each row's top feature: 7-day MAE | — | 19.6 → 8.9 d (−10.7 [−12.2, −9.1]) |
| Delete each row's top feature: 21-day MAE | — | +5.7 d worse |
| 15-day reporting latency on every scene: 7-day MAE | 6.14 → 6.32 d | gap shrinks ~1.7 d at every horizon |

SHAP splits each forecast into additive contributions, one per feature, that sum to the difference between that forecast and the average forecast; a signed contribution of +17 days means that feature alone pushes the forecast 17 days later. **Attribution.** The clock's signed contribution flips from −12.1 days on SICKLE to +17.0 days on Odisha: that is the three-week bias of Section 7.2, located in one feature (Figure 10a). **Faithfulness.** Removing features in SHAP order moves the forecast four to five times further than removing them at random, so the attributions are faithful to the model (Figure 10b). **Intervention.** Deleting each Odisha row's single top-ranked feature cuts the 7-day error by 10.7 days, but raises the 21-day error, showing the clock still carries useful information at long leads.

![Figure 10](figures/fig7_xai.png)

**Figure 10.** *(a) Signed SHAP contribution of the season clock by horizon: negative on Tamil Nadu, strongly positive on Odisha. (b) Deletion curves: SHAP-ordered deletion moves the forecast far more than random deletion in both regions.*

**Testing the proposal's hypothesis.** The proposal hypothesised that Tamil Nadu models rely on soil drying after irrigation stops 10–15 days before harvest, so masking that period should shrink the 7-day transfer gap. The masking ablation was redesigned before use: masking the 15 days before the *true* harvest leaks the date through the edge of the gap, so that version was discarded before any result was used. The redesign applies a 15-day reporting latency to every scene instead. SICKLE's 7-day error barely moves, and the transfer gap shrinks by a similar amount at *every* horizon. **The hypothesis is not supported**: Tamil Nadu models do not lean on the final fortnight, and the 7-day gap is caused by the clock.

## 8. Current Progress and Reflection

### 8.1 Progress against the plan

The proposal committed to "the pipeline and an M1 baseline" by this report. Progress is ahead of that on the primary objective (Table 19). Two parts of the proposal have not been delivered as written: the temporal convolutional network has not been built, and the pseudo-label harvest detector is optical rather than radar. Both are discussed in Sections 7–8.

**Table 19**
*Work Completed, by Phase (5 November – 27 November 2026)*

| Phase | Dates | Main outputs | Key finding |
|---|---|---|---|
| P0 Set-up and feasibility | 5–13 Nov | Python environment, CI, Earth Engine access, cost pilot, data audits (Table 2) | SICKLE is smaller than described; field polygons need a size floor |
| P0b Open questions | 17–19 Nov | Decisions D-018 to D-027; cropland-filter check; neighbour-group split | A land-cover filter removes more real fields than false ones |
| P1 Registry and labels | 19–20 Nov | 292,060-field registry; labelling tool; 200 fields labelled | The labeller, not the imagery, limits label precision |
| P2 M1 on SICKLE | 19–23 Nov | Baselines, 7-arm ablation, feature selection, pooling, CQR | The calendar beats every satellite feature set |
| P2b CSISA | 23 Nov | Survey ingested and an external analysis reproduced | Pre-freeze evidence disclosed (D-034) |
| Freeze | 25–26 Nov | `protocol-v1` tag, five leakage tests in CI | Draft scoring rule would have flattered MAE by 1.6 days |
| P3 M2 | 26 Nov | Spread test, zero-shot, adaptation, XAI, one unlock | The transfer gap is the season clock |

### 8.2 Against the success criteria

**Table 20**
*Progress Against O1's Success Criteria*

| Criterion (proposal) | Status | Comment |
|---|---|---|
| MAE ≤ 7 d at 14-day horizon on held-out SICKLE | Met on development split (6.16 d); held-out test ~11 Dec | Reached without satellite inputs, so the operative test is beating the calendar arm like for like (frozen in `protocol-v1`) |
| Odisha interval coverage within 5 points of nominal | Met after recalibration (90.3% headline); not met zero-shot (81.5%) | Judged with the measured 3-point label-noise correction |
| Transfer gap reported with 95% CIs | Met | Paired block bootstrap on the locked set |

A 7-day target that a calendar can meet does not, on its own, show that a remote-sensing forecaster works. The protocol therefore adds a like-for-like comparison against the calendar-only arm. This narrows the criterion; it does not replace it, and it is recorded in the decision log.

### 8.3 Threats to validity

1. **Possible circularity in the Odisha labels.** Odisha labels, pseudo-labels and the best features all come from Sentinel-2. The headline 7-day error (4.9 days) is *below* the labeller's own self-disagreement (6–9 days), consistent with a model that has partly learned how the labeller reads a green-to-brown transition rather than when harvest happened. The independent farmer-reported CSISA set (4.6 days at 7 days for the comparable arm) partly mitigates this, but it is from another year and its licence is unconfirmed. Planned: a radar-only few-shot arm and the three-annotator re-tick (D-029).
2. **Small samples.** 33 SICKLE neighbour groups and 61 + 92 Odisha fields give wide bootstrap intervals; "not separated" means not separated at this sample size, not proven equal.
3. **One season in Odisha.** All Odisha labels are from 2025–26, so the adapted model has not met an unseen year. The 2026–27 replay will have only detector-based truth unless about 50 replay-season fields are labelled in January (D-018, Option C).
4. **Unequal inputs across domains.** SICKLE weather is per 110 km tile because coordinates are withheld, and the two domains use different cloud masks, so part of any transfer gap could be feature quality rather than climate (D-023, D-027).
5. **Selection optimism.** About 0.2 days of M1's 6.32 came from un-nested choices. M2's headline arm was chosen by a pre-written rule, but the alternative (few-shot base+S1+S2) is better on all-lead error and in Bolangir; both are reported.

### 8.4 Deviations from the proposal

- **The temporal CNN has not been built**, so integrated gradients, which need a differentiable model, have not been applied. This is the most visible gap and is scheduled first (Section 9).
- **The pseudo-label detector is optical, not radar**, for the measured reason in Table 16.
- **CSISA has returned** as a calendar prior and secondary test set after D-005 had excluded it.
- **SICKLE is smaller than stated** (131 plots / 319 seasons with exact dates, not 388 plots).
- **Two planned steps were gated out by evidence.** Landsat-8 thermal features were conditional on optical data earning a place in M1, which it did not; the gate saved the time.

Each deviation is recorded in the decision log with its date and reasoning.

### 8.5 Is this a computer-science contribution?

The supervisor's main criticism of early drafts was that the project read like agronomy. The results so far are machine-learning findings:

- **Forecasting.** A feature-set ablation with a calendar control showed sensor and calendar models are redundant, and explained why; feature-selection experiments showed relevance is not utility; temporal pooling improved every feature set; Mondrian CQR handled non-exchangeability created by the model's own aggregation.
- **Evaluation methodology.** Scoring rules for interval-valued labels were measured before freezing, and leakage checks were mutation-tested.
- **Transfer.** A pre-registered, falsifiable prediction was tested before tuning; adapted forecasters recovered the full transfer gap; coverage was measured before and after recalibration.
- **Explainability.** Attributions were shown to be faithful and then used diagnostically: they located the failure in one feature, an intervention confirmed it, and a named hypothesis from the proposal was rejected.

## 9. Future Work and Revised Plan

Progress on O1 is ahead of the proposal timeline, so effort shifts towards completing O1's missing component (the CNN) and starting O2 earlier (Table 21, Figure 11).

Three changes from the proposal's plan follow from the results above. First, the temporal CNN is now a test of a specific question rather than a second model for its own sake: whether a network reading the raw radar and optical sequences can beat the calendar on SICKLE's unique-date plots, where the trees could not, and whether integrated gradients locate the same clock failure as SHAP. Second, a radar-only few-shot arm is added to bound the label circularity of Section 8.3. Third, M3 will take M1's full forecast distribution rather than its point, because the 25-day interval is wider than the sowing window. The SICKLE locked set stays untouched until the CNN's arm list is frozen.

**Table 21**
*Revised Plan, December 2026 – April 2027*

| Period | Work | Output |
|---|---|---|
| 28 Nov – 3 Dec | Interim report | This report |
| 4 – 10 Dec | Temporal CNN for M1 (Pelletier et al., 2019), LSTM comparison if time allows; freeze M1 arm list | Second model family; integrated gradients possible |
| ~11 Dec | Single unlock of the locked SICKLE test set | M1 held-out results per horizon |
| Dec | Integrated gradients + deletion test on the CNN; radar-only few-shot ablation; three-annotator rice re-tick (D-029) | Complete XAI comparison; circularity bounded |
| Dec – Jan | 2026–27 ingestion for the replay (ingest only, no tuning); `replay-models` tag | Replay inputs ready |
| Jan 2027 | Decide whether to hand-label ~50 2026–27 fields (D-018, Option C) | Better replay reference, if done |
| Jan – Feb | M3 sowing window: S1 waterlogging (Carranza et al., 2019) + FAO-56 water balance (Allen et al., 1998), initialised from NISAR/SMAP (Entekhabi et al., 2010) | RQ2a vs fixed 1 Nov–15 Dec window |
| Jan – Feb | M4 PU ranking: nnPU (Kiryo et al., 2017) vs Elkan–Noto, class-prior sensitivity, SHAP reason codes | RQ2b vs SMAP classes |
| Feb – early Mar | Integration, alerts (generated, not sent), Streamlit dashboard, replay over 13 issue dates | RQ3 |
| 5 Mar | Model freeze | |
| Mar – 7 Apr | Dissertation writing | |
| 8 – 14 Apr | Buffer | |
| 15 Apr / 29 Apr | Final dissertation / presentation | |

![Figure 11](figures/fig8_gantt.png)

**Figure 11.** *Revised Gantt chart, December 2026 – April 2027, coloured by objective.*

**Table 22**
*Main Risks and Responses*

| Risk | Response |
|---|---|
| CNN underfits on ~255 development samples | Report as a finding; try the 588 recalled dates as down-weighted weak labels (D-024's planned ablation) |
| Label circularity explains part of M2's headline | Radar-only few-shot arm, CSISA cross-check, three-annotator re-tick; state the bound |
| NISAR provisional soil moisture unreliable | Fall back to SMAP; report the dry edge at landscape scale |
| No licence reply (SICKLE, CSISA) | Plans assume no reply; CSISA results stay provisional and can be removed without touching the primary test |
| Replay has no 2026–27 hand labels | Detector-based reference, validated on past labels; optional January labelling |

## 10. Professional, Legal and Ethical Considerations

**Ethics approval and human participants.** An ethics application was submitted by the 12 November deadline. The project involves no human participants: no farmer or officer is contacted, and alerts are generated but never sent.

**Data and privacy.** All satellite data is public. SICKLE plot locations are withheld by its authors for privacy, and this project deliberately did not try to recover them from image metadata (D-023), using only the coarse satellite tile identifier for weather. The CSISA surveys carry no stated licence, so raw rows are not redistributed, only group-level statistics are reported, and results built on them are marked provisional.

**Security.** Credentials (the Earth Engine service-account key and the NASA Earthdata login) are kept outside the repository.

**Accuracy of claims.** Because outputs could influence where seed is distributed, every forecast carries an interval, and the report states what its tests cannot establish: the label-noise floor, the circularity risk and the single season.

**Cost.** The budget is RM0–100. All compute runs on Earth Engine's noncommercial tier and a personal laptop.

## 11. Conclusion

The primary objective is substantially complete ahead of schedule. The project has a leakage-tested per-field pipeline for two Odisha districts, a hand-labelled target-region test set, an evaluation protocol frozen before the numbers it governs existed, and a harvest forecaster that meets its accuracy target on Tamil Nadu development data.

The more interesting results are the explanations behind the numbers. In Tamil Nadu, harvest dates are set by irrigation schedule and variety, which the calendar captures and the satellite cannot add to. In Odisha, the monsoon spreads planting by about three weeks, so a transferred model that trusts the calendar fails, and faithful attributions locate the failure in that one feature. A small number of target-region labels recovers the whole gap, and recalibration restores interval coverage.

The next four months complete O1 with a neural forecaster and its attributions, run the held-out SICKLE test, and build the sowing-window and PU-ranking components that turn a harvest forecast into the field-level sowing advice the project set out to produce.

## References

Ajay, A., Craufurd, P., Kumar, V., Samaddar, A., Malik, R. K., Sharma, S., Ranjan, H., Singh, A. K., Paudel, G., Pundir, A. K., Poonia, S., Kumar, A., Kumar, P., Singh, D. K., Singh, M., Iftikar, W., Ignatius, M., Banik, N., Mohapatra, B., . . . McDonald, A. (2022). Large survey dataset of rice production practices applied by farmers on their largest farm plot during 2018 in India. *Data in Brief, 45*, Article 108625. https://doi.org/10.1016/j.dib.2022.108625

Ajay, A., Craufurd, P., Sharma, S., Ranjan, H., Samaddar, A., Poudel, G., Malik, R. K., Singh, B., Panneerselvam, P., Singh, A. K., Rai, A., Keil, A., & McDonald, A. (2021). *Data on farmers' rice production practices during 2017 monsoon season from eastern states of India* [Data set]. CIMMYT Research Data & Software Repository Network. https://hdl.handle.net/11529/10548605

Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop evapotranspiration: Guidelines for computing crop water requirements* (FAO Irrigation and Drainage Paper No. 56). Food and Agriculture Organization of the United Nations.

Behera, B., Nanda, S. S., Gulati, J. M. L., Sahoo, B. K., Behura, A. K., Mohapatra, A. K., & Behera, S. D. (2020). Overview of agronomic research for greening rice (*Oryza sativa*)-fallows during winter in India. *Indian Journal of Agronomy, 65*(3), 243–263. https://doi.org/10.59797/ija.v65i3.2971

Bekker, J., & Davis, J. (2020). Learning from positive and unlabeled data: A survey. *Machine Learning, 109*(4), 719–760. https://doi.org/10.1007/s10994-020-05877-5

Brinkhoff, J., Dunn, B. W., Dunn, T., Schultz, A., & Hart, J. (2025). Forecasting field rice grain moisture content using Sentinel-2 and weather data. *Precision Agriculture, 26*(1), Article 28. https://doi.org/10.1007/s11119-025-10228-2

Brinkhoff, J., McGavin, S., Jha, S., & Groat, M. (2026). *Project snapshot: Real-time remote sensing-based monitoring for the rice industry* [Fact sheet]. AgriFutures Australia. https://agrifutures.com.au/product/project-snapshot-real-time-remote-sensing-based-monitoring-for-the-rice-industry/

Carranza, C., Benninga, H., van der Velde, R., & van der Ploeg, M. (2019). Monitoring agricultural field trafficability using Sentinel-1. *Agricultural Water Management, 224*, Article 105698. https://doi.org/10.1016/j.agwat.2019.105698

Chandna, P. K., & Mondal, S. (2020). Analyzing multi-year rice-fallow dynamics in Odisha using multi-temporal Landsat-8 OLI and Sentinel-1 data. *GIScience & Remote Sensing, 57*(4), 431–449. https://doi.org/10.1080/15481603.2020.1731074

Desloires, J., Ienco, D., Botrel, A., & Ranc, N. (2022). Positive unlabelled learning for satellite images' time series analysis: An application to cereal and forest mapping. *Remote Sensing, 14*(1), Article 140. https://doi.org/10.3390/rs14010140

Drusch, M., Del Bello, U., Carlier, S., Colin, O., Fernandez, V., Gascon, F., Hoersch, B., Isola, C., Laberinti, P., Martimort, P., Meygret, A., Spoto, F., Sy, O., Marchese, F., & Bargellini, P. (2012). Sentinel-2: ESA's optical high-resolution mission for GMES operational services. *Remote Sensing of Environment, 120*, 25–36. https://doi.org/10.1016/j.rse.2011.11.026

Efron, B., & Tibshirani, R. J. (1993). *An introduction to the bootstrap*. Chapman & Hall.

Elkan, C., & Noto, K. (2008). Learning classifiers from only positive and unlabeled data. In *Proceedings of the 14th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 213–220). Association for Computing Machinery. https://doi.org/10.1145/1401890.1401920

Entekhabi, D., Njoku, E. G., O'Neill, P. E., Kellogg, K. H., Crow, W. T., Edelstein, W. N., Entin, J. K., Goodman, S. D., Jackson, T. J., Johnson, J., Kimball, J., Piepmeier, J. R., Koster, R. D., Martin, N., McDonald, K. C., Moghaddam, M., Moran, S., Reichle, R., Shi, J. C., . . . Van Zyl, J. (2010). The Soil Moisture Active Passive (SMAP) mission. *Proceedings of the IEEE, 98*(5), 704–716. https://doi.org/10.1109/JPROC.2010.2043918

Funk, C., Peterson, P., Landsfeld, M., Pedreros, D., Verdin, J., Shukla, S., Husak, G., Rowland, J., Harrison, L., Hoell, A., & Michaelsen, J. (2015). The climate hazards infrared precipitation with stations—A new environmental record for monitoring extremes. *Scientific Data, 2*, Article 150066. https://doi.org/10.1038/sdata.2015.66

Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D., & Moore, R. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment, 202*, 18–27. https://doi.org/10.1016/j.rse.2017.06.031

Jha, S. K., Brinkhoff, J., Robson, A. J., & Dunn, B. W. (2025). Integrating remote sensing and weather time series for Australian irrigated rice phenology prediction. *Remote Sensing, 17*(17), Article 3050. https://doi.org/10.3390/rs17173050

Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A highly efficient gradient boosting decision tree. In *Advances in Neural Information Processing Systems* (Vol. 30, pp. 3146–3154). Curran Associates.

Kerner, H., Chaudhari, S., Ghosh, A., Robinson, C., Ahmad, A., Choi, E., Jacobs, N., Holmes, C., Mohr, M., Dodhia, R., Lavista Ferres, J. M., & Marcus, J. (2025). Fields of The World: A machine learning benchmark dataset for global agricultural field boundary segmentation. *Proceedings of the AAAI Conference on Artificial Intelligence, 39*(27), 28151–28159. https://doi.org/10.1609/aaai.v39i27.35034

Kiryo, R., Niu, G., du Plessis, M. C., & Sugiyama, M. (2017). Positive-unlabeled learning with non-negative risk estimator. In *Advances in Neural Information Processing Systems* (Vol. 30, pp. 1675–1685). Curran Associates.

Kumar, R., Mishra, J. S., Upadhyay, P. K., & Hans, H. (2019). Rice fallows in the eastern India: Problems and prospects. *Indian Journal of Agricultural Sciences, 89*(4), 567–577. https://doi.org/10.56093/ijas.v89i4.88838

Kursa, M. B., & Rudnicki, W. R. (2010). Feature selection with the Boruta package. *Journal of Statistical Software, 36*(11), 1–13. https://doi.org/10.18637/jss.v036.i11

Lee, D.-H. (2013, June). *Pseudo-label: The simple and efficient semi-supervised learning method for deep neural networks* [Paper presentation]. ICML 2013 Workshop on Challenges in Representation Learning, Atlanta, GA, United States.

Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N., & Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence, 2*(1), 56–67. https://doi.org/10.1038/s42256-019-0138-9

Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. In *Advances in Neural Information Processing Systems* (Vol. 30, pp. 4765–4774). Curran Associates.

Malik, A. I., Ali, M. O., Zaman, M. S., Flower, K., Rahman, M. M., & Erskine, W. (2016). Relay sowing of lentil (*Lens culinaris* subsp. *culinaris*) to intensify rice-based cropping. *The Journal of Agricultural Science, 154*(5), 850–857. https://doi.org/10.1017/S0021859614001324

Mimić, G., Mishra, A. K., Marković, M., Živaljević, B., Pavlović, D., & Marko, O. (2025). Machine learning-based harvest date detection and prediction using SAR data for the Vojvodina region (Serbia). *Sensors, 25*(7), Article 2239. https://doi.org/10.3390/s25072239

Muñoz-Sabater, J., Dutra, E., Agustí-Panareda, A., Albergel, C., Arduini, G., Balsamo, G., Boussetta, S., Choulga, M., Harrigan, S., Hersbach, H., Martens, B., Miralles, D. G., Piles, M., Rodríguez-Fernández, N. J., Zsoter, E., Buontempo, C., & Thépaut, J.-N. (2021). ERA5-Land: A state-of-the-art global reanalysis dataset for land applications. *Earth System Science Data, 13*(9), 4349–4383. https://doi.org/10.5194/essd-13-4349-2021

Narayanarao, B., Nandi, R., Jackson, T. M., Mitra, B., Ghosh, A., Karmacharya, S., Rana, G., Nisho, A. I., & Chaudhary, A. (2026). The hidden cost of land fallowing: Food insecurity in the Eastern Gangetic Plains. *Sustainable Futures, 11*, Article 101683. https://doi.org/10.1016/j.sftr.2026.101683

Nyborg, J., Pelletier, C., Lefèvre, S., & Assent, I. (2022). TimeMatch: Unsupervised cross-region adaptation by temporal shift estimation. *ISPRS Journal of Photogrammetry and Remote Sensing, 188*, 301–313. https://doi.org/10.1016/j.isprsjprs.2022.04.018

Olofsson, P., Foody, G. M., Herold, M., Stehman, S. V., Woodcock, C. E., & Wulder, M. A. (2014). Good practices for estimating area and assessing accuracy of land change. *Remote Sensing of Environment, 148*, 42–57. https://doi.org/10.1016/j.rse.2014.02.015

Pelletier, C., Webb, G. I., & Petitjean, F. (2019). Temporal convolutional neural network for the classification of satellite image time series. *Remote Sensing, 11*(5), Article 523. https://doi.org/10.3390/rs11050523

Roberts, D. R., Bahn, V., Ciuti, S., Boyce, M. S., Elith, J., Guillera-Arroita, G., Hauenstein, S., Lahoz-Monfort, J. J., Schröder, B., Thuiller, W., Warton, D. I., Wintle, B. A., Hartig, F., & Dormann, C. F. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography, 40*(8), 913–929. https://doi.org/10.1111/ecog.02881

Romano, Y., Patterson, E., & Candès, E. (2019). Conformalized quantile regression. In *Advances in Neural Information Processing Systems* (Vol. 32, pp. 3543–3553). Curran Associates.

Samek, W., Binder, A., Montavon, G., Lapuschkin, S., & Müller, K.-R. (2017). Evaluating the visualization of what a deep neural network has learned. *IEEE Transactions on Neural Networks and Learning Systems, 28*(11), 2660–2673. https://doi.org/10.1109/TNNLS.2016.2599820

Sani, D., Mahato, S., Saini, S., Agarwal, H. K., Devshali, C. C., Anand, S., Arora, G., & Jayaraman, T. (2024). SICKLE: A multi-sensor satellite imagery dataset annotated with multiple key cropping parameters. In *Proceedings of the IEEE/CVF Winter Conference on Applications of Computer Vision* (pp. 5995–6004). IEEE.

Singh, R. K., Biradar, C., Sarker, A., Dogra, A., & Rizvi, J. (2021). Mapping areas for growing pulses in rice fallows using multi-criteria spatial decisions. In P. K. Shit, P. Das, G. S. Bhunia, & D. Dutta (Eds.), *Mapping, monitoring, and modeling land and water resources: Advanced techniques using open source software* (pp. 21–32). CRC Press. https://doi.org/10.1201/9781003181293-3

Singha, M., Dong, J., Zhang, G., & Xiao, X. (2019). High resolution paddy rice maps in cloud-prone Bangladesh and Northeast India using Sentinel-1 data. *Scientific Data, 6*, Article 26. https://doi.org/10.1038/s41597-019-0036-3

Srivastava, A., Yeggina, P., Challa, K., Variar, M., Patnaik, B., Rath, J., & Darshith, S. (2025, December 11). From pixels to production: How geospatial intelligence is driving sustainable intensification of rice fallows in Odisha. *Rice Today*. https://ricetoday.irri.org/from-pixels-to-production-how-geospatial-intelligence-is-driving-sustainable-intensification-of-rice-fallows-in-odisha/

Srivastava, A. K., Borah, S. B., Ghosh Dastidar, P., Sharma, A., Gogoi, D., Goswami, P., Deka, G., Khandai, S., Borgohain, R., Singh, S., & Bhattacharyya, A. (2023). Rice-fallow targeting for cropping intensification through geospatial technologies in the rice belt of northeast India. *Agriculture, 13*(8), Article 1509. https://doi.org/10.3390/agriculture13081509

Subrahmaniyan, K., Kumar, G. S., Subramanian, E., Raju, M., Veeramani, P., & Ravi, V. (2023). Crop establishment methods and moisture mitigation practices in rice fallow blackgram for productivity enhancement in Cauvery Delta Zone of Tamil Nadu. *Legume Research, 46*(4), 502–505. https://doi.org/10.18805/LR-4364

Sundararajan, M., Taly, A., & Yan, Q. (2017). Axiomatic attribution for deep networks. In *Proceedings of the 34th International Conference on Machine Learning* (Vol. 70, pp. 3319–3328). PMLR. https://proceedings.mlr.press/v70/sundararajan17a.html

Tibshirani, R. J., Foygel Barber, R., Candès, E., & Ramdas, A. (2019). Conformal prediction under covariate shift. In *Advances in Neural Information Processing Systems* (Vol. 32, pp. 2530–2540). Curran Associates.

Torres, R., Snoeij, P., Geudtner, D., Bibby, D., Davidson, M., Attema, E., Potin, P., Rommen, B., Floury, N., Brown, M., Navas Traver, I., Deghaye, P., Duesmann, B., Rosich, B., Miranda, N., Bruno, C., L'Abbate, M., Croci, R., Pietropaolo, A., . . . Rostan, F. (2012). GMES Sentinel-1 mission. *Remote Sensing of Environment, 120*, 9–24. https://doi.org/10.1016/j.rse.2011.05.028

Vovk, V. (2012). Conditional validity of inductive conformal predictors. In *Proceedings of the Asian Conference on Machine Learning* (Vol. 25, pp. 475–490). PMLR.

Wang, H., Yao, Y., Liu, J., Zhang, X., Zhao, Y., Li, S., Liu, Z., Zhang, X., & Zeng, Y. (2025). Unsupervised cross-regional and cross-year adaptation by climate indicator discrepancy for crop classification. *Journal of Remote Sensing, 5*, Article 0439. https://doi.org/10.34133/remotesensing.0439

## Appendix A. Decision Log Summary

| ID | Date | Decision |
|---|---|---|
| D-016 | 10 Nov | Field unit = FTW polygons ≥ 0.1 ha |
| D-017 | 13 Nov | Pull per-field tables with `computeFeatures`, chunked and resumable |
| D-018 | 17 Nov | Odisha hand labels: past season, ~200 fields, single labeller |
| D-019 | 17 Nov | No 2026–27 data before the freeze, enforced in code |
| D-020 | 17 Nov | No land-cover filter; WorldCover fraction kept as a column |
| D-021 | 17 Nov | Rice mask: strict radar rule → pseudo-labels → classifier, early-season data only |
| D-022 | 17 Nov | SICKLE split by neighbour group, ~20% locked |
| D-023 | 19 Nov | SICKLE weather is regional, not per plot |
| D-024 | 19 Nov | Recalled "typical" SICKLE dates excluded |
| D-025 | 19 Nov | Two sampling strata (amended: in practice one near-uniform sample) |
| D-026 | 19 Nov | Keep one FTW vintage (2025) |
| D-027 | 19 Nov | SICKLE weather per satellite tile |
| D-028 | 22 Nov | Sentinel-2 in the feature table (later amended: out of M1's point model) |
| D-029 | 22 Nov | Rice tick re-made by three annotators |
| D-030 | 23 Nov | M1 = four calendar features + temporal pooling |
| D-031 | 23 Nov | Pre-registered prediction: Odisha transplanting spread ≫ 10 d |
| D-032 | 23 Nov | Mondrian CQR per accumulation stratum |
| D-033/34 | 23 Nov | CSISA returns; disclosure of pre-freeze evidence |
| D-035 | 26 Nov | Protocol frozen as `protocol-v1` |
| D-036 | 26 Nov | M2 arms frozen; optical pseudo-labels; one unlock spent |

## Appendix B. Glossary

**Indian agricultural and place terms**

- **Kharif / rabi.** India's monsoon (June–November) and dry winter (November–March) cropping seasons.
- **Samba.** The main September–February rice crop of Tamil Nadu's Cauvery delta.
- **Boro.** Irrigated rice grown in the dry season (sown in winter, harvested around April–May).
- **Rice fallow.** Land that grew kharif rice and is left idle in rabi.
- **Pulse; lentil; black gram.** Edible legume crops; black gram is a small black bean used for dal.
- **Relay / zero-till sowing.** Sowing into the standing crop before harvest, or into unploughed soil after it.
- **Transplanting / direct seeding / beushening.** Moving nursery seedlings into a flooded field / sowing seed straight into the field / cross-ploughing young direct-seeded rice after rain ponds.
- **Rainfed.** Watered by rain only, with no irrigation.
- **District / block.** Administrative units below the state; a block groups dozens of villages.
- **Extension officer.** A government agricultural adviser working with farmers.
- **Odisha; Tamil Nadu; Cauvery delta.** An eastern coastal state; a south-eastern state; the irrigated delta of the Cauvery river in Tamil Nadu.
- **MTU 7029.** A widely grown Indian rice variety (also called Swarna).
- **CSISA; IRRI.** Cereal Systems Initiative for South Asia (a research programme that ran farmer surveys); International Rice Research Institute.

**Technical terms**

- **Backscatter (VV, VH).** Radar energy returned to the satellite in two polarisations; VH rises as a canopy grows.
- **NDVI.** Normalised difference vegetation index, an optical greenness measure.
- **Lead / horizon.** Days between the issue date and the harvest.
- **Issue date (`as_of`).** The date a forecast is made; no input may post-date it.
- **Coverage.** The share of true values that fall inside the prediction intervals.
- **Pooling (here).** Averaging the harvest dates implied by a field's forecasts up to the issue date.
- **Zero-shot / few-shot.** Applying a model to a new region with no target labels / with a small number of them.
- **AOPC.** Area over the perturbation curve: the mean output change in a deletion test.

## Appendix C. Reproducibility Pointers

| Result | Script | Output |
|---|---|---|
| SICKLE profile, neighbour groups | `scripts/sickle_profile.py`, `sickle_neighbour_groups.py` | `data/interim/sickle_neighbour_groups.csv` |
| Cropland filter check | `scripts/cropland_filter_check.py` | `data/interim/cropland_check/` |
| Field registry | `scripts/build_field_registry.py` | `data/processed/fields.parquet` |
| M1 baselines | `scripts/sickle_m1_baselines.py` | `runs/sickle_m1_baselines.csv` |
| M1 ablation and pooling | `scripts/sickle_m1_lightgbm.py` | `runs/sickle_m1_lightgbm.csv` |
| M1 intervals | `scripts/sickle_m1_conformal.py` | `runs/sickle_m1_conformal.csv` |
| CSISA reproduction | `scripts/csisa_calendar_stats.py` | `reports/csisa_calendar_stats.md` |
| Scoring-rule check | `scripts/interval_rule_check.py` | `runs/interval_rule_check.csv` |
| Transplanting spread (D-031) | `scripts/odisha_transplant_spread.py` | `runs/odisha_transplant_spread.csv` |
| Zero-shot / sensor arms | `scripts/odisha_m2_zero_shot.py`, `odisha_m2_sensors.py` | `runs/odisha_m2_zero_shot.csv`, `odisha_m2_sensors.csv` |
| Detectors, adaptation, final unlock | `scripts/odisha_m2_adapt.py`, `odisha_m2_final.py` | `runs/odisha_m2_adapt_detectors.csv`, `odisha_m2_final.csv`, `_pairs.csv` |
| XAI | `scripts/odisha_m2_xai.py` | `runs/odisha_m2_xai_*.csv` |
| Figures 1–11 | `reports/figures/make_figures.py` | `reports/figures/*.png` |

Git tags: `protocol-v1` (evaluation protocol), `m2-arms-frozen` (M2 arm list before the unlock).
