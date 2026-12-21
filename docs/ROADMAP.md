# Roadmap

Last updated: 21 December 2026

This is the current plan of work, built from the submitted proposal (Section 8, Figure 2) and the university deadlines. It shows what needs to exist by when, what depends on what, and where there's slack. Dates for internal milestones are estimates; move them when reality says so, and note why in `LOG.md`.

---

## Fixed dates

These come from outside the project and don't move.

| Date | What | Notes |
|---|---|---|
| 29 Oct 2026 | Proposal submitted | Done |
| 12 Nov 2026 | Ethics application | Expected to be low-risk: public data, no human participants, alerts not sent |
| 3 Dec 2026 | Interim report | Needs: working pipeline, Odisha test set under way, first M1 results |
| 15 Apr 2027 | Final dissertation | |
| 29 Apr 2027 | Presentation slides | |

Dates the university hasn't confirmed in our notes: autumn exam period and winter break. Add them here when known — they eat into December–January.

## Commitments made in the proposal

These are what the proposal told the reader would happen. They shape the plan but can be renegotiated with the supervisor if there's a good reason.

| Date | Commitment |
|---|---|
| 3 Dec 2026 | Pipeline and M1 baseline ready for interim report |
| 30 Nov 2026 | Replay evaluation protocol frozen, before any 2026–27 imagery is used |
| 11 Dec 2026 | M1 held-out results complete |
| mid-Dec 2026 → | M2, M3, M4 |
| 5 Mar 2027 | Model freeze |
| ~8 Apr 2027 | One week of buffer before final report |

---

## Phases at a glance

```
Nov 2026          Dec            Jan 2027        Feb            Mar            Apr
|-- P0 setup --|
|------ P1 data pipeline + registry ------|
     |---- P1b Odisha hand labels ----|
         |------ P2 M1 forecaster ------|
                        ◆ 30 Nov protocol freeze
                              ◆ 3 Dec interim   ◆ 11 Dec M1 held-out
                                  |------ P3 M2 transfer + XAI ------|
                                              |-- P3b reliability round --|
                                                 |---- P4 M3 window + M4 PU ----|
                                                              |-- P5 integrate, replay, dashboard --|
                                                                               ◆ 5 Mar model freeze
                                                                          |------- P6 writing -------|
                                                                                        ◆ 15 Apr  ◆ 29 Apr
```

The critical path runs P1 → P2 → P3 → P5 → P6. M3 and M4 (P4) are extensions per the proposal ("O1 is the main goal, while O2 and O3 are extensions"), so they have more room to shrink if time runs short.

---

## P0 — Setup (5–12 Nov)

**Goal:** be able to pull data and run code without friction.

- Repo scaffold, environment pinned (`pyproject.toml` or `environment.yml`), pre-commit, basic CI running tests.
- Earth Engine noncommercial project registered; check which quota tier applies and measure cost on a tiny area (see `DATA.md` on quotas).
- NASA Earthdata login (NISAR, SMAP).
- Download SICKLE; confirm what's actually in it (plot count, which dates, which sensors, licence).
- Ethics application submitted (12 Nov).

**Useful output for the dissertation:** a short "environment and reproducibility" paragraph. Draft (13 Nov 2026; update the data-version details as P1 lands):

> All code is in a version-controlled repository. The Python environment (3.12) is managed with `uv` and pinned by a lockfile, so `uv sync` rebuilds the exact package versions used for every reported result. Formatting and lint checks (ruff) run as pre-commit hooks, and a GitHub Actions workflow runs the same checks plus the test suite on every push. Study areas, field filters and other settings live in versioned config files rather than in code. Heavy raster processing runs in Google Earth Engine (noncommercial Community tier) and per-field tables are pulled to local disk; every external dataset is recorded with the date its availability and processing level were checked. Credentials (Earth Engine service-account key, NASA Earthdata login) are kept outside the repository. Reported results are tied to git tags (`protocol-v1`, model freeze), so each figure can be traced to the code and configuration that produced it.

### P0 step tracker (agreed 5 Nov 2026; status as of 6 Nov)

| # | Who | Step | Status | Notes / where to pick up |
|---|---|---|---|---|
| 1 | Eashwar (Claude drafts) | Ethics application | ✅ Done (13 Nov) | Submitted by the 12 Nov deadline |
| 2 | Eashwar | Accounts: GEE noncommercial project, Earthdata, SICKLE form, GitHub repo | ✅ Done | GEE project `rice-fallow-radar`, Community tier (D-015). SICKLE email to authors drafted (licence, test set, coordinates) |
| 3 | Claude | Repo scaffold (uv/Py 3.12, ruff, pre-commit, pytest, CI, Makefile, configs) | ✅ Done, committed and pushed | D-014. CI green on `main` (11 Nov) |
| 4 | Eashwar | Local auth | ✅ Done | Browser OAuth blocked → GEE uses service account `rfr-earthengine` (key at `~/.config/earthengine/rfr-sa.json`, loaded by `ingest/earth_engine.init()`). Earthdata creds in `~/.netrc` |
| 5 | Claude | GEE smoke test + EECU cost pilot | ✅ Done (cost measured; export destination open) | Pilot measured EECU (tasks failed only at write: SA has no Drive quota). S1 ≈ 10 EECU-h/season for both districts; CHIRPS per-field is ~300 h → must sample per coarse pixel. Asset root still not writable by SA → use `computeFeatures` pulls in P1 or fix IAM. See DATA.md §Earth Engine compute |
| 6 | Claude | Earthdata / NISAR check | ✅ Done | See DATA.md §NISAR: no data before Oct 2025; ~36% valid cells, uncertainty ~0.04 m³/m³ |
| 7 | Eashwar → Claude | SICKLE download + inspection | ✅ Done (licence pending from authors) | `scripts/sickle_profile.py` reproduces DATA.md §SICKLE. 319 exact labels / 131 plots / 2019–20; test split empty; patches run past harvest (truncate at `as_of`); official split leaks spatially (137/319) → propose neighbour-graph grouped split; authors' S1 hindcast 8.7 d MAE |
| 8 | Claude → Eashwar | FTW quality check (stats + sample map; Eashwar eyeballs) | ✅ Done (provisional unit: D-016) | Stats: median ~0.04 ha, no confidence in India. `scripts/ftw_sample_map.py` → `data/interim/ftw_check/index.html` (12 cells, 6 per district). Eashwar's ratings: 1 good, 4 usable, 2 usable/poor, 4 poor, 1 can't tell. Verdict + filter in DATA.md §FTW and D-016 |
| 9 | Claude | Docs: LOG, DATA, DECISIONS, reproducibility paragraph | ✅ Done | Reproducibility paragraph drafted above (13 Nov); EE export route in D-017 |

## P1 — Data pipeline and field registry (5–25 Nov)

**Goal:** for any set of fields and any `as_of` date, produce a clean feature table using only data that existed on that date.

- **Field registry.** Fields of The World polygons for Bolangir and Baleswar; quality gates (minimum area, shape sanity, overlap, coverage); a stable `field_id`. The October review found FTW polygons can be fragmented on smallholder plots — measure that here before building on it.
- **Rice mask.** Which polygons were kharif rice this year (radar-based rule or existing product).
- **Per-field time series.** Sentinel-1 VV/VH backscatter (with time since last pass, because revisit varies), Sentinel-2 indices and cloud mask, weather (CHIRPS rainfall, ERA5-Land temperature and evaporation), moisture (SMAP, NISAR).
- **SICKLE in the same format** so M1 trains on exactly the features it will see in Odisha.
- **`build_features(field_ids, as_of)`** as the single entry point for both training and live/replay rows, failing loudly if any input post-dates `as_of`.
- **Tests:** schema tests, leakage tests, a small fixture area that runs end-to-end in seconds.

**Possible shortcuts if this drags:** start with Sentinel-1 + CHIRPS only (enough for an M1 baseline) and add the rest after the interim report.

## P1b — Odisha hand-labelled test set (mid-Nov → early Dec)

**Goal:** 150–200 fields in the two districts with harvest week labelled from cloud-free Sentinel-2.

- Write down the labelling protocol first (what visual change counts as "harvested", how to record uncertainty, what to skip). It goes in the dissertation.
- Sample across both districts and across land types, not just the easy, cloud-free fields — note the sampling scheme because it limits what conclusions can be drawn.
- Label a subset twice (or after a gap) to estimate your own label noise.
- Keep a held-out portion that no model ever touches until final evaluation.
- Ask IRRI whether their Odisha ground-truth points can be shared; treat as a bonus, not a dependency.

This set is the backbone of M2 and also validates the radar harvest detector that produces pseudo-labels, so it's worth doing carefully.

## P2 — M1 harvest forecaster (10 Nov → 11 Dec)

**Goal:** a forecaster with held-out SICKLE results at 7/14/21-day horizons, beating the baselines, with calibrated intervals.

0. **Done 22 Nov (FREEZE_PLAN A; the plan is archived at `docs/archive/FREEZE_PLAN.md`):** per-plot S2 series (`data/interim/sickle_s2_series.parquet`).
   NDVI's pre-harvest decline is stronger and earlier than S1's VH drop, which is what justifies
   putting optical into M1's features (decision 1 of `docs/archive/FREEZE_PLAN.md`). See LOG 22 Nov.
1. Baselines first: average harvest date; phenology rule from the radar curve. These are fast and give the interim report something solid even if the models wobble. **Done 19 Nov:** 12.0 d [9.9, 14.3] and 17.1 d [16.1, 18.2] out of fold on the dev split (`runs/sickle_m1_baselines.csv`). The radar rule loses to the calendar; see LOG 19 Nov for why, and note the proposal's ≤ 7 d target now looks demanding.
2. LightGBM on hand-built time-series features at each horizon. **Done 22 Nov** as a 7-arm
   feature-set ablation (`runs/sickle_m1_lightgbm.csv`): best arm **7.41 d**, which more than
   beats the 12.0 d baseline — but it is the **calendar-only** arm, and no arm carrying satellite
   data separates from it. Sensors with no calendar reach 7.86 d, so the two information sources
   are redundant rather than one being useless. See LOG 22 Nov; this reframes P3.
2b. **Re-opened 23 Nov (FREEZE_PLAN C′) and the null now has a mechanism and a better model.**
   (a) 56% of dev rows sit on harvest dates **shared across plots** — farmer recall rounding to a
   village date, spanning 3.4 neighbour groups, so grouped folds do not contain it. Stratify and the
   null splits in two: calendar **4.94 d** where sensors are significantly *worse*, **10.29 d** where
   `base+s1` is significantly *better*. (b) Harvest date here is set by **variety + transplanting**
   (oracle **4.60 d**), and the delta is too tightly scheduled for a satellite to recover either
   (transplanting sd 10.0 d; a learned detector loses to the season median) — D-031 turns that into a
   pre-registered prediction for Odisha. (c) **A better point model: 7.41 → 6.32 d** [4.97, 7.99], and
   6.16 / 6.16 / 6.08 d at 7/14/21 days, from temporal pooling across issue dates plus dropping 53
   features — D-030. No feature-selection algorithm beat the clock, including ones allowed to cheat.
2c. **Done 23 Nov (FREEZE_PLAN C″): C′ is now code.** `area_acres` out of the base block, temporal
   pooling in `models.m1_lightgbm.pool_predictions` with a leakage test that caught a real
   misalignment bug, and `runs/sickle_m1_lightgbm.csv` regenerated as 16 arms × 17 subsets.
   Reproduces D-030 exactly (**6.32 d** [4.97, 7.99]; 6.16 / 6.16 / 6.08 at 7/14/21 d) and puts the
   stratified arm comparison in the published run: on unique-date plots `base+s1` beats the
   calendar by **−1.44 d** [−2.27, −0.22], on shared-date plots every sensor arm is worse. The
   shared-date share is restated 56% → **58.5%** (definition now fixed in code).
3. **Done 23 Nov (FREEZE_PLAN D): conformalised quantile regression.** CQR on the D-030 model with
   the conformal offset calibrated **per accumulation stratum** (D-032):
   **92.3% coverage [89, 96] at 24.8 d mean width**, 90% target, against 97.2% / 31.6 d for a
   single marginal offset. Conditional coverage is reported by lead, season, `n_acc` and
   shared/unique harvest date; the 7-day bucket (86.3%) and two seasons (~84%) miss nominal and are
   reported as such. **The width is the task, not the method** — |err| p90 is 15.3 d and an oracle
   fixed-width interval needs 30.3 d, so M1's interval is wider than the sowing window it feeds.
   `runs/sickle_m1_conformal.csv`; rules frozen in `EVALUATION.md` §Interval quality.
4. **Done 18 Dec (D-038):** temporal CNN and LSTM, plus TempCNN with self-supervised pretraining.
   No network beats the calendar (best 9.36 d raw); pretraining helps on dev, not on locked (D-039).
5. Grouped splits by plot, year and spatial block; bootstrap CIs.

**For the interim report (3 Dec):** pipeline diagram, field registry stats, SICKLE baseline + first LightGBM numbers, Odisha labelling progress, revised plan.

**By 11 Dec:** full held-out results per horizon.

## Protocol freeze (30 Nov)

**✅ Done 26 Nov — `protocol-v1` tagged (D-035).** The plan for the window (agreed 22 Nov) is
archived at `docs/archive/FREEZE_PLAN.md`. What was frozen: `EVALUATION.md` sections marked *(v1)*
— like-for-like O1, interval rules 1–6 (rule 5 measured and redesigned), five leakage checks as CI tests on
synthetic data, the CSISA secondary set, the M2 protocol (order of operations, season mapping,
pass direction, D-031's rule) and the replay protocol (13 Tuesdays, 3 Nov 2026 – 26 Jan 2027, the
source-lag table in `eval.availability`). After this, 2026–27 imagery can be ingested but not used
to choose models or thresholds.

## P3 — M2 transfer and diagnosis (mid-Dec → end Jan)

**Goal:** quantify the Tamil Nadu → Odisha transfer gap and how much of it adaptation recovers, and explain the remaining gap.

- Zero-shot M1 on Odisha labels → gap measurement.
- Radar harvest detector validated on Odisha hand labels → pseudo-labels.
- Temporal-shift estimation (TimeMatch-style) and pseudo-label training.
- Few-shot fine-tuning on a small labelled Odisha subset.
- Conformal recalibration on Odisha labels; coverage before and after.
- Attributions (SHAP for trees, integrated gradients for the CNN), deletion test for faithfulness, and the masking ablation (does masking the post-irrigation drying period shrink the 7-day gap?).

**Ready to start (26 Nov 2026).** In order, per `EVALUATION.md` §M2 protocol:

1. ✅ *(26 Nov: D-031 holds, 20.8 d)* `uv run python scripts/odisha_transplant_spread.py` — D-031's measurement, 2 × 2,000 fields,
   S1 Jun–Sep 2025, resumable. Its verdict decides where the dissertation's weight goes.
2. ✅ *(26 Nov: `scripts/odisha_m2_zero_shot.py`)* Zero-shot arms on the free 40%: `features.odisha_m1.build` gives the rows (499 from 61 fields),
   `eval.interval_scoring` scores them, `features.odisha_calendar.zero_shot_harvest` is the
   Odisha-calendar arm. Needs a small script that trains `calendar-4+pool` on all SICKLE dev.
4. ✅ *(26 Nov: `odisha_m2_adapt.py`, `odisha_m2_xai.py`, `odisha_m2_final.py`)* Adaptation, diagnosis, one unlock (D-036).
3. ✅ *(26 Nov: `scripts/odisha_m2_sensors.py`)* Odisha sensor features: `ingest.s1.series` exists and was smoke-tested; the S2 pull reuses
   `ingest.s2`; both go through `eval.availability.visible`.

**Added 23 Nov 2026 (D-033/D-034), in priority order:**

- **The D-031 measurement comes first.** Transplanting/flooding-date spread across the Odisha field
  registry from Sentinel-1, before any Odisha harvest model is tuned. CSISA now gives it a
  disclosed prior to be checked against (**10.4 d pooled Odisha, 5.7 d in Baleswar**, against
  SICKLE's 10.0 d — D-034), which makes the measurement more interesting, not less: the two sources
  measure different things and currently disagree with D-031's prediction.
- **The "Odisha-calendar" zero-shot arm** in the transfer ablation (MODELS.md §M2 design note).
  Built already (`features/odisha_calendar.py`); needs only to be scored.
- ✅ *(26 Nov: `ingest/s1.py` written and smoke-tested on 3 Baleswar fields)* **A Sentinel-1 per-geometry puller** — `ingest/s1.py`, which did not exist then; `ee_cost_pilot.py`
  is the only S1 reducer in the repo and it samples coarse cells, not arbitrary geometries. Needed
  anyway for the Odisha feature builder, and separately for the CSISA Balasore cells: **110 m boxes
  around the 118 3-dp cells, 2018 season**. Note there are **no 2018 FTW polygons**, so this is
  boxes-not-fields by necessity, and the boxes mix neighbouring fields — which is a reason to treat
  the Balasore set as secondary (EVALUATION.md). Reuse D-017's `computeFeatures` route and D-027's
  per-tile weather pattern.
- **Scoring the CSISA Balasore secondary set** (185 farmers, 118 cells, interval-valued, τ sweep),
  provisional on the licence question (OPEN_QUESTIONS #14).
- *Stretch, not in scope:* training M1 on CSISA labels. 1,049 Odisha transplanted rows is more
  labels than SICKLE has, but at ~110 m boxes, the wrong years and no field boundaries, so it is a
  separate experiment rather than a drop-in label source.

This phase produces the most distinctive research result. If time is short, protect the gap measurement and the ablation; drop model variants first.

## P3b: Reliability and improvement round (19 Dec → Jan)

**Goal:** improve M1/M2 where the evidence says it is possible, measured to the publication standard in `CLAUDE.md` §End goal. Every number in this round either comes from saved predictions and is labelled post hoc, or comes from a nested grouped CV whose candidate list and decision rule were frozen before it ran.

**Why this phase exists (18 Dec review; three research agents plus a code audit):**
- Both locked sets are spent: Odisha on 26 Nov (D-036), SICKLE on 18 Dec (D-039). Re-scoring them cannot show an improvement.
- M2's few-shot intervals use the same fold-models-to-refit recipe that failed on SICKLE (`odisha_m2_adapt.py:243`, `odisha_m2_final.py:86`). Its quantile models also ignore the ×3 hand-row weight that the point model uses.
- M2's frozen headline `few s1+s2` forecasts early by −8.4 d over all leads, against −4.1 d for `few base+s1+s2`. All-lead MAE is 9.29 against 6.59 d. M3 opens its window from this forecast, so the bias carries straight into M3.
- Satellite arms lose 1.5–2.4 d on a held-out year; the clock barely moves (D-038). The replay is a new year.
- Nothing downstream consumes M1/M2 yet (M3/M4 have no code), so this is the cheapest moment to change them.

**Ground rules:**
- 2026–27 data is never used here; it stays the final whole-pipeline test (P5).
- The spent locked sets rejoin the development pool. Odisha then has all 153 labelled fields and SICKLE all 305 samples.
- Nested grouped CV: 0.05° blocks for Odisha, neighbour groups for SICKLE, with model selection inside the outer loop (Cawley & Talbot 2010, JMLR).
- All 153 Odisha labels come from one season (2025–26), so this round can test "unseen fields" but not "unseen year" in Odisha. The year question is tested on SICKLE (leave-one-year-out) here, and in Odisha only by the replay.

### P3b step tracker (agreed 19 Dec 2026)

| # | Who | Step | Status | Notes / where to pick up |
|---|---|---|---|---|
| 1 | Eashwar | Licence emails to the SICKLE and CSISA contacts | Open | Publication needs a stated licence for both (D-033, OPEN_QUESTIONS #14). Nothing in this round waits on the replies |
| 2 | Claude | Reporting upgrades from saved predictions (post hoc, no model retrained) | Open | RMSE per horizon (promised in RQ1, never reported). Skill score against the calendar / seasonal-mean baselines. Mean signed error for M1 (M2 has it, D-037). MAE by issue week alongside the true-lead buckets. Odisha locked fields that share a 0.05° block with a free field (audit says 13 of 92), scored with and without them. One DECISIONS entry, labelled post hoc |
| 3 | Claude | Label-noise floor | Open | Odisha: the 20 repeat labels (16 both-`ok` pairs; DATA.md §Odisha hand labels). SICKLE: shared and rounded farmer dates (58.5% of dev rows on shared dates; 16% repeat month-day across years). Simulate clean forecasts plus noise of that size to see what MAE the labels alone produce. A dissertation figure |
| 4 | Claude | Few-shot learning curve on Odisha | Open, **after step 5** | Train on 15 / 30 / 45 / 61 / all labelled fields (several random draws per size, block-grouped CV), for every frozen candidate. It uses the same labels as the selection, so it waits for the freeze (D-040 item 8). Shows whether more Odisha *training* labels would help. A result in its own right (EVALUATION.md "Learning curves") |
| 5 | Claude → Eashwar | Pre-register the round | **Rules agreed 21 Dec (D-040); config and tag open** | First get Eashwar's yes on the scorecard form (D-040 item 1). Then write the frozen config in `configs/`: candidates, scorecard, selection rule, primary comparison, Holm list, folds and seeds, how the one-standard-error tie is computed, how the residual model is built, and which clock-only baseline (SICKLE-trained or Odisha-trained) is used. Tag `round2-frozen` before any candidate is scored |
| 6 | Claude | Interval fix | Open | CV+ / jackknife+ (Barber et al. 2021): the fold models predict the target rows, so the offsets and the target come from the same models. Same sample weights for the quantile and point models. Applies to M1 and M2. Sets M3's input interface as (point, lo, hi) from the fold ensemble (OPEN_QUESTIONS, D-039) |
| 7 | Claude | Nested-CV harness and candidates | Open | List fixed in D-040 item 4: `few s1+s2`; `few base+s1+s2`; `in-region s1+s2`; `in-region base+s1+s2`; 50/50 blend of the two `few` arms (forecast-combination puzzle, Smith & Wallis 2009); clock-prior residual model; interval-censored loss on the inner-loop winner only. Thermal-time clock only if it passes the strict SICKLE leave-one-year-out gate (D-040 item 5); it needs the Odisha ERA5-Land ingest that M3 needs anyway. Not pursued, cited as considered: pseudo-label arms, Kalman/state-space tracking, Presto and other foundation models, MAML, crop-model assimilation (18 Dec literature review) |
| 8 | Claude | Select and record | Open | Apply the frozen rule, write a DECISIONS entry and tag the selected harvest model **before step 9 starts** (D-040 cost b). The selected models go forward to `replay-models` together with M3/M4 (P5) |
| 9 | Eashwar (Claude drafts protocol) | 2026–27 hand labels, late Jan 2027 (D-018 Option C, D-040 items 9–11) | Agreed 21 Dec; protocol v2 open | The replay's primary reference, replacing detector truth, whose ~8 d noise would hide differences between arms. 150 new fields, each labelled twice on different days, **unassisted**, blind to every forecast, optical imagery only. Fields still green are rechecked after 15 Feb. Labels stay sealed until `replay-models` is tagged. Write `LABELLING_PROTOCOL.md` v2 before starting. These labels are an answer key only and never tune anything |
| — | — | *Fallback, not scheduled:* Option A, 2024–25 Odisha as a held-out year | Parked | About 150 new hand labels on a pre-cutoff season no model has seen. Gives an Odisha year-shift test before the replay. Take it up only if step 9 does not happen, or if step 4 shows labels are worth more than expected |

**Order (revised 21 Dec, D-040):** 2 and 3 now, as they need no decisions. Then 5 → 4 → 6 → 7 → 8, and step 9 in late January, after 8 is tagged. Step 1 (licence emails) is deferred by Eashwar and blocks nothing.

**Reviewer attack surface to keep in view:**
- One Odisha season.
- One labeller, with 6–9 d repeat noise.
- Nine SICKLE locked groups make thin bootstrap CIs.
- Every SICKLE and Odisha number is post hoc once the locked sets are spent.

The replay with blind 2026–27 hand labels is the answer to all four. That makes step 9 the most valuable item in this phase.

## P4 — M3 window and M4 success model (Jan → end Feb)

*Eashwar's target (21 Dec 2026): M3 and M4 finished by the end of February. That leaves about a week before the 5 March model freeze, so P5's weekly job and replay harness get built alongside P4, not after it.*

**M3:** wet edge from Sentinel-1 waterlogging after harvest; dry edge from an FAO-56 soil-water balance initialised from NISAR/SMAP and driven by weather; field state per week. Evaluate against observed state vs. the fixed 1 Nov–15 Dec window.

**M4:** positives from past winter green-up on the rice mask (excluding irrigated wheat/mustard); nnPU with Elkan–Noto as the simpler comparison; class-prior sensitivity; SHAP reason codes; validate against AgriFieldNet and SMAP-threshold baseline.

These are extensions. A smaller, honest version of each (e.g., M3 rules only, M4 with one learner) is still a complete result.

## P5 — Integration, replay, dashboard (Feb → 5 Mar)

- Weekly job that runs the whole chain for an issue date.
- Replay every weekly issue date Nov 2026–Jan 2027 using only data available on each date; score against observations gathered afterwards.
- Alert templates (Odia + English) from state crop guidelines — native-speaker check on Odia text if possible.
- Streamlit dashboard: map, per-field forecast with interval, window state, rank and reason codes.
- Model freeze 5 Mar (git tag).

## P6 — Writing (Mar → 15 Apr), slides (16–29 Apr)

Writing should start earlier in pieces: the literature review is mostly done from the proposal; methods sections can be drafted as each phase ends. `LOG.md` entries and saved figures make this much faster.

---

## If things slip

Options in rough order of least damage, to pick from as needed:

1. Drop the LSTM and keep LightGBM + temporal CNN.
2. M4 with nnPU only, no Elkan–Noto comparison.
3. M3 dry edge from SMAP only if NISAR is unreliable.
4. Dashboard as a minimal Streamlit page; alerts as generated text files.
5. M2 limited to zero-shot vs. few-shot fine-tuning (no pseudo-labelling).
6. Narrow the replay to fewer issue dates.

Any of these should be noted in `DECISIONS.md` and acknowledged as a limitation.

## Status

| Phase | Status | Notes |
|---|---|---|
| P0 Setup | ✅ Done (13 Nov) | See P0 step tracker |
| P1 Pipeline | ✅ Field registry done (19 Nov) | `data/processed/fields.parquet`, 292,060 fields; SICKLE feature builder done; Odisha has the calendar rows (`features/odisha_m1.py`) and an S1 puller (`ingest/s1.py`), sensor features are P3 |
| P1b Odisha labels | ✅ Labelled (20 Nov) | 153 harvest intervals of 200 fields; `data/processed/odisha_labels.parquet`, 60% eval-locked. See DATA.md §Odisha hand labels |
| P2 M1 | ✅ Done (18 Dec) | Dev: **6.32 d** [4.97, 7.99] (calendar-4+pool, D-030), 92.3% / 24.8 d intervals (D-032). TempCNN/LSTM (+ self-supervised pretraining) lose at 9.4–11.6 d (D-038). **Locked SICKLE, scored once (D-039): 5.96 d all leads, 6.87 d at 14 d, 7.60 d on held-out years**; sensors do not beat the clock on either stratum. Frozen intervals failed (100% / 63.7%); post-hoc CV+ control 96.0% / 92.5%. Split-leakage and held-out-year checks done. Left: write-up |
| Protocol freeze | ✅ Done (26 Nov) | `protocol-v1` tagged; D-035. Five leakage checks run in CI on synthetic data; interval-label scoring measured on SICKLE before freezing and redesigned (midpoint MAE, bias-corrected intersection coverage) |
| CSISA (D-033) | Ingested | Both surveys downloaded, md5-pinned and tested; `data/processed/csisa_rice.parquet` (14,746 rows), `reports/csisa_calendar_stats.md` reproduces the 23 Nov review, calendar prior built. Blocked only on the licence contact (OPEN_QUESTIONS #14), which nothing waits for |
| P3 M2 | ✅ Done (26 Nov) | Steps 1–4 done; locked 60% unlocked once (D-036). Zero-shot M1 20.6/17.6/14.2 d at 7/14/21 d, coverage 81.5%. Frozen headline `few s1+s2` **4.9/5.8/6.9 d**, coverage **90.3%** after Odisha recalibration (O1 met); pseudo-labels alone 7.1/7.8/8.3 d. SHAP + deletion test locate the gap in the clock; drying-period hypothesis not supported. CSISA Balasore scored (secondary). Left: write-up only |
| P3b Reliability round | Planned (19 Dec) | Step tracker in §P3b. Interval fix (CV+), bias, learning curve, noise floor and a pre-registered nested-CV candidate round on old data only; January 2026–27 hand labels as the replay's answer key |
| P4 M3/M4 | Not started | Waits on P3b step 6 for the forecast interface (point, lo, hi from the fold ensemble) |
| P5 Integration | Not started | |
| P6 Writing | Not started | Interim report submitted (3 Dec); its sources are in git history at `97351ef` |
