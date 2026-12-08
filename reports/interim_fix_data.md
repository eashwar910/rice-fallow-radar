# Interim report fix data

Gathered 8 Dec 2026 from the repository at commit `7cc27cb` (main). Nothing in the report was edited.
Units: days to 1 decimal, percentages to 1 decimal. CIs are 95%.

**Bootstrap used everywhere below:** `rice_fallow_radar.models.m1_baselines.bootstrap_mean`, the same function `scripts/odisha_m2_final.py` uses: **2,000 resamples, seed 0**, resampling whole groups: 0.05° (~5 km) blocks on Odisha, villages on CSISA, neighbour groups on SICKLE. Paired differences bootstrap the per-row error difference over the same groups.

**Code:** new statistics come from `scripts/odisha_m2_posthoc.py` (commit `7cc27cb`), which reads saved predictions only. Outputs: `runs/odisha_m2_posthoc_{bias,pairs,practical,pooling}.csv` (`runs/` is git-ignored, so regenerate with `uv run python scripts/odisha_m2_posthoc.py`). Decision-log entry: **D-037** in `docs/DECISIONS.md`.

---

## 0. Correction to item 1: the "new arm" already exists and was pre-registered

The arm "In-region only, S1+S2 (no clock)" is **not new**. It is `in-region s1+s2` in `configs/m2_arms.json`: feature set `s1+s2` (the same columns as the headline `few s1+s2`, with no `season_cat` and no calendar/clock features), training set `few` (free 40% hand rows only, weight ×3, no SICKLE rows), and the same tuning (`L._tune`, `splits.SEED`) and CQR/conformal path as `in-region base+s1+s2`. It was frozen under tag `m2-arms-frozen` before the unlock and **scored once at the unlock** by `scripts/odisha_m2_final.py`. Its locked numbers are already in `runs/odisha_m2_final.csv` (and its CSISA numbers in `runs/odisha_m2_final_csisa.csv`).

So I did not train or re-score anything. The report can describe this arm as **pre-registered**, which is stronger than a post-hoc control. The post-hoc parts (D-037) are only the extra statistics: bias, the three new paired differences in §2, practical accuracy in §3, and the figure. The arm itself is not post-hoc.

Its free-40% development mean per-horizon MAE was 6.12 d (frozen file), behind `few s1+s2` (5.72), `few base+s1+s2` (5.90) and `in-region base+s1+s2` (6.03), so the pre-stated rule did not pick it as headline.

---

## 1. In-region S1+S2 (`in-region s1+s2`)

### 1a. Locked 60% (757 rows, 92 fields; read from `runs/odisha_m2_final.csv`, bias from the post-hoc script)

| Horizon | Midpoint MAE [CI] | Coverage after Odisha recal. [CI] | Mean width | Bias (pred − midpoint) [CI] |
|---|---|---|---|---|
| 7 d | **4.5** [3.9, 5.2] | 95.9% [93.7, 97.0] | 22.6 d | −1.5 [−2.6, −0.4] |
| 14 d | **5.3** [4.6, 6.0] | 95.9% [93.7, 97.0] | 22.6 d | −2.9 [−4.1, −1.7] |
| 21 d | **6.1** [5.2, 7.0] | 89.4% [83.5, 93.8] | 22.7 d | −4.3 [−5.6, −3.1] |
| All leads | **8.3** [7.3, 9.3] | 91.5% [88.1, 94.3] | 34.9 d | −6.9 [−8.3, −5.6] |

(Exact 2-dp values: 4.51, 5.25, 6.05, 8.26.) Coverage is intersection coverage minus the frozen 3.0-point optimism correction (`COV_BIAS`), the same as every other arm. "Recalibration" is the frozen Mondrian split-conformal (accumulation stratum, label midpoint), calibrated on all free-40% rows using their out-of-sample CV quantiles. Negative bias means the forecast is early (it predicts harvest sooner than the label midpoint).

Context, same table, headline `few s1+s2`: MAE 4.9 / 5.8 / 6.9 / 9.3 d; coverage 97.0 / 95.9 / 91.6 / 90.3%; mean width 22.5 / 21.8 / 21.8 / 31.6 d; bias −2.5 / −4.1 / −5.6 / −8.4 d.
`in-region base+s1+s2`: MAE 5.4 / 5.9 / 6.3 / 6.8 d; bias −1.0 / −2.0 / −3.0 / −4.5 d.
`few base+s1+s2`: MAE 5.5 / 6.0 / 6.3 / 6.6 d; bias −0.8 / −1.8 / −2.8 / −4.1 d.

### 1b. Free 40%, development CV (499 rows, 61 fields; grouped 5-fold over blocks; from `runs/odisha_m2_adapt.csv`)

| Horizon | Midpoint MAE [CI] | Coverage, cross-conformal [CI] | Mean width | Bias [CI] |
|---|---|---|---|---|
| 7 d | 5.6 [4.7, 6.8] | 92.1% [86.2, 97.0] | 23.3 d | −0.7 [−2.5, +1.1] |
| 14 d | 6.0 [4.9, 7.3] | 92.1% [85.9, 97.0] | 23.3 d | −2.2 [−4.0, −0.3] |
| 21 d | 6.7 [5.5, 8.1] | 90.4% [83.7, 95.4] | 23.2 d | −3.7 [−5.5, −1.8] |
| All leads | 8.5 [7.1, 10.0] | 90.0% [83.5, 95.0] | 34.7 d | −6.3 [−8.3, −4.4] |

On the free 40% the coverage comes from the development cross-conformal: each fold is widened by offsets fitted on the other four folds.

### 1c. Per district, locked 60%

| District | All-lead MAE [CI] | 7-d MAE [CI] | Fields |
|---|---|---|---|
| Baleswar | 7.4 [6.2, 8.6] | 4.5 [3.8, 5.2] | 50 |
| Bolangir | 9.4 [7.8, 11.0] | 4.6 [3.5, 5.8] | 42 |

For comparison, headline `few s1+s2`: Baleswar 7.5 / 4.3, Bolangir 11.4 / 5.6. Both s1+s2 arms lose more in Bolangir at long leads. The base+s1+s2 arms do not (in-region base+s1+s2: Bolangir 6.7 all leads).

### 1d. CSISA Balasore 2018 secondary set (headline τ = 7, 118 cells, village CI; from `runs/odisha_m2_final_csisa.csv`)

| Horizon | `in-region s1+s2` | headline `few s1+s2` | `few base+s1+s2` | zero-shot M1 |
|---|---|---|---|---|
| 7 d | **4.4** [3.8, 5.0] | 7.4 [6.8, 8.0] | 4.6 [4.0, 5.3] | 20.6 [20.3, 20.9] |
| 14 d | **4.5** [3.9, 5.1] | 4.7 [4.0, 5.3] | 5.5 [4.7, 6.4] | 18.2 [17.9, 18.5] |
| 21 d | **4.9** [4.1, 5.8] | 2.5 [2.3, 2.8] | 6.5 [5.5, 7.6] | 15.3 [15.0, 15.6] |

---

## 2. Paired differences, locked 60% (post-hoc, D-037)

Negative = first arm better. The paired block bootstrap uses 0.05° blocks, 2,000 resamples, seed 0.

| Comparison | 7 d | 14 d | 21 d | All leads |
|---|---|---|---|---|
| (a) Few-shot S1+S2 − In-region S1+S2 | +0.4 [−0.3, +1.2] | +0.6 [−0.2, +1.4] | **+0.8 [+0.0, +1.7]** | **+1.0 [+0.3, +1.9]** |
| (b) Few-shot base+S1+S2 − In-region base+S1+S2 | +0.1 [−0.2, +0.4] | +0.1 [−0.2, +0.4] | +0.1 [−0.2, +0.4] | −0.2 [−0.5, +0.1] |
| (c) Few-shot S1+S2 − Pseudo-labels base+S1+S2 | **−2.2 [−3.2, −1.1]** | **−2.0 [−3.2, −0.8]** | **−1.4 [−2.7, −0.1]** | +0.1 [−1.4, +1.7] |

(2-dp: (a) 0.39 [−0.33, 1.17], 0.56 [−0.21, 1.41], 0.82 [0.04, 1.68], 1.03 [0.25, 1.89]; (c) −2.20 [−3.24, −1.10], −2.01 [−3.15, −0.79], −1.42 [−2.69, −0.06], 0.08 [−1.40, 1.66].)

What this means for the report:
- **Adding SICKLE rows to the Odisha hand labels does not help on the locked set.** With S1+S2 features it hurts slightly (significant on all leads, borderline at 21 d). With base+S1+S2 the difference is ~0 at every horizon. The honest reading: the transfer recovered by the "few-shot" arm is largely the in-region labels' doing.
- The headline beats pseudo-labels at every forecast horizon, but not on all leads, where the headline's growing early bias at long leads catches up with it.

---

## 3. Practical accuracy, locked 60% (post-hoc, D-037; 92 fields per horizon)

### 3a. Share of forecasts within ±k days of the label midpoint [block CI]

| Arm | Horizon | ±3 d | ±7 d | ±14 d |
|---|---|---|---|---|
| Few-shot S1+S2 (headline) | 7 d | 40.2% [30.2, 51.0] | 76.1% [67.0, 84.4] | 93.5% [88.2, 97.8] |
| In-region S1+S2 | 7 d | 40.2% [30.7, 49.5] | 75.0% [66.3, 82.8] | 97.8% [94.5, 100.0] |
| Few-shot base+S1+S2 | 7 d | 37.0% [27.3, 46.7] | 69.6% [60.4, 78.1] | 93.5% [88.3, 97.9] |
| Zero-shot M1 | 7 d | 1.1% [0.0, 3.3] | 3.3% [0.0, 7.4] | 5.4% [1.1, 10.3] |
| Few-shot S1+S2 (headline) | 14 d | 33.7% [23.6, 44.1] | 75.0% [65.9, 83.5] | 91.3% [85.6, 96.6] |
| In-region S1+S2 | 14 d | 33.7% [24.7, 42.9] | 73.9% [65.2, 82.1] | 95.7% [91.2, 98.9] |
| Few-shot base+S1+S2 | 14 d | 32.6% [23.2, 42.4] | 68.5% [59.8, 77.2] | 91.3% [85.4, 96.7] |
| Zero-shot M1 | 14 d | 1.1% [0.0, 3.3] | 2.2% [0.0, 5.4] | 5.4% [1.1, 10.3] |

### 3b. Interval width at the 7-d horizon (Odisha-recalibrated 90% interval)

| Arm | Median width | 90th-percentile width | Mean width |
|---|---|---|---|
| Few-shot S1+S2 (headline) | 22.0 d | 28.3 d | 22.5 d |
| In-region S1+S2 | 23.2 d | 28.3 d | 22.6 d |
| Few-shot base+S1+S2 | 18.6 d | 22.7 d | 18.9 d |
| Zero-shot M1 | 28.1 d | 30.7 d | 28.7 d |

Zero-shot M1's interval here is also the Odisha-recalibrated one (`zero-shot M1 lo/hi`), not the SICKLE-only "before" interval.

---

## 4. Pooling significance, SICKLE development split (post-hoc, D-037)

The paired group bootstrap is over SICKLE neighbour groups (2,000 resamples, seed 0) on the out-of-fold rows in `runs/sickle_m1_lightgbm_rows.parquet` (2,169 rows; 241 per horizon). Diff = MAE(unpooled) − MAE(pooled); positive = pooling helps.

| Feature set | Horizon | Unpooled | Pooled | Diff [CI] |
|---|---|---|---|---|
| Calendar-4 | 7 d | 7.8 | 6.2 | +1.7 [−0.7, +4.0] |
| Calendar-4 | 14 d | 7.6 | 6.2 | +1.4 [−0.7, +3.5] |
| Calendar-4 | 21 d | 7.7 | 6.1 | +1.6 [−0.3, +3.6] |
| Calendar-4 | All leads | 7.3 | 6.3 | +1.0 [−0.2, +2.2] |
| All features | 7 d | 7.6 | 6.6 | +1.0 [−0.7, +2.6] |
| All features | 14 d | 7.4 | 6.6 | +0.8 [−0.7, +2.1] |
| All features | 21 d | 7.7 | 6.7 | +1.0 [−0.4, +2.2] |
| All features | All leads | 7.8 | 7.0 | +0.7 [−0.2, +1.4] |

**None of the pooling gains is separated from zero** on the SICKLE development split, though all point the same way. The report should not call the 7.29 → 6.32 d improvement significant. (Pooling still changes coverage, which is a separate claim; see `runs/sickle_m1_conformal.csv`.)

---

## 5. Figure

**`reports/figures/fig7_v2.png`** (absolute: `/Users/eashwarsiddha/Documents/UoNM/Year3/FYP/rice-fallow-radar/reports/figures/fig7_v2.png`)

This is the report's Figure 7 (`fig5_m2_horizons.png`, drawn by `fig_m2`) plus "In-region S1+S2" and "In-region base+S1+S2". It uses the same block-bootstrap CIs and style, and the dodge is generalised to 8 arms. The original file is unchanged. `make_figures.py` now has `fig_m2_horizons(arms, out)` shared by `fig_m2` (original) and `fig_m2_v2` (new). Note: `fig7_xai.png` in the repo is a different figure (report Figure 10).

Suggested caption addition: "In-region arms (no Tamil Nadu rows) were pre-registered and scored at the same unlock; In-region S1+S2 matches or beats the few-shot headline at every horizon."

---

## 6. Facts

### 6a. Remote and tags
- Remote: `https://github.com/eashwar910/rice-fallow-radar.git`
- `protocol-v1`: annotated tag object `eef214c750fd9d900cfc8db7ef03945c32dd4d13` → commit **`16263b8a37011f04cc8c87f599b2a78e0bb5262b`** ("Point F: freeze the evaluation protocol as protocol-v1, and get M2 ready", 26 Nov)
- `m2-arms-frozen`: annotated tag object `592e8870800881901963e2641652e76cd055f90f` → commit **`ad4900d35b6306298a9141616b99db4da55df649`** ("P3 adaptation + XAI on the free 40%; freeze the M2 arm list before the unlock", 26 Nov)
- Neither tag was touched.

### 6b. Tests and CI
- **52 automated tests** (`uv run pytest -q`: 52 passed in 5.5 s, 8 Dec, across 9 test files in `tests/`).
- CI (`.github/workflows/ci.yml`): the latest run on main (commit `93584e8`, 3 Dec) **passed**, and so did the four runs before it. This was checked before today's commits were pushed.

### 6c. Hand-labelling protocol
- File: `docs/LABELLING_PROTOCOL.md`. Full text is reproduced verbatim in the Appendix at the end of this file.
- Tool: `scripts/odisha_label_tool.py` builds the offline page `data/interim/odisha_labels/index.html`. Raw labels are in `data/interim/odisha_labels/labels_2026-11-20.csv`.
- **Screenshot: not found** (no screenshot or image of the tool in the repo). To take one: the page is already built. Open `data/interim/odisha_labels/index.html` in a browser (if the chips folder is missing, rebuild with `uv run python scripts/odisha_label_tool.py`). Pick a field with a clear harvest so the green/brown chip borders and the NDVI curve show, then press ⌘⇧4 and then Space to capture the window. Progress is kept in the browser's localStorage, so the page may open on your saved queue position. That does no harm. Just don't download a new CSV over the existing one.

### 6d. Ethics
- Found: the application was **submitted** by the 12 Nov deadline. Sources: `docs/ROADMAP.md` (line 68 "Ethics application submitted (12 Nov)", tracker row "✅ Done (13 Nov) | Submitted by the 12 Nov deadline"), `docs/LOG.md` ("ethics submitted (by 12 Nov)"), and the vault project note and `Daily/2026-11-13.md`.
- **Outcome (approved / pending / conditions): not found** in the repo or the Obsidian vault. No email record of it is in the repo. Check your university inbox or the ethics portal.

### 6e. Commits 19–27 Nov 2026 (by day)
**19 Nov**
- cb7b4c4 Docs: D-023 regional SICKLE weather, D-024 rough labels excluded
- 4bfcc16 P1 field registry, P1b labelling tool, first M1 baselines
- 9a51717 Amend D-025: the kharif stratum criterion turned out non-selective
- d4928d7 Retry chip fetches once: Earth Engine returns the odd 503 over ~6k requests
- d804917 P1b: all 6,156 labelling chips generated, page rebuilt and ready

**20 Nov**
- 59147cb P1b labelling done: 153 harvest intervals, ingested and eval-locked

**21 Nov**: no commits

**22 Nov**
- 02c6fe7 P2/FREEZE_PLAN A: per-plot SICKLE Sentinel-2 series with cloud masking
- 48bb8db P2/FREEZE_PLAN B: S2 features in the M1 table (42 -> 57 columns)
- fac9a4c P2/FREEZE_PLAN C: LightGBM feature-set ablation -- the calendar wins

**23 Nov**
- be90db6 P2/FREEZE_PLAN C': explain the null, and 7.41 -> 6.32 d
- 866b9cf P2/FREEZE_PLAN D: conformalised quantile regression for M1
- 123b035 D-033/D-034: CSISA ingested and reproduced, and it argues with D-031

**24–25 Nov**: no commits

**26 Nov**
- 16263b8 Point F: freeze the evaluation protocol as protocol-v1, and get M2 ready
- 3f9b97e P3 steps 1-2: D-031 holds (20.8 d), zero-shot M1 transfers its clock, not its skill
- 7c35284 P3 step 3: zero-shot sensor arms -- take the clock away and the 7 d gap nearly closes
- ad4900d P3 adaptation + XAI on the free 40%; freeze the M2 arm list before the unlock
- 768c29b M2 done: one unlock of the locked 60%, CSISA Balasore scored, docs updated

**27 Nov**
- 942c3c9 Interim report draft (3 Dec) and LOG entry

(Within each day, oldest first. 18 commits in total.)

### 6f. Temporal CNN and SICKLE held-out unlock (as of 8 Dec 2026)
- **Temporal CNN: not started.** There is no CNN/LSTM code in `src/`, `scripts/` or `tests/`, and no torch usage. `docs/ROADMAP.md` lists it as P2 step 4, "Left". The Gantt in `make_figures.py` schedules it for 4–10 Dec. No commits have landed since 3 Dec.
- **SICKLE held-out unlock: not done.** No held-out run exists in `runs/`. The ROADMAP status row says "Left: temporal CNN (step 4) and the SICKLE locked-test unlock (~11 Dec)". There is no M1 held-out MAE or coverage to report. The only M1 numbers are development: pooled 6.32 d [4.97, 7.99] and 92.3% / 24.8 d (D-032).

### 6g. Report source
- Tracked in the repo: **`reports/interim_report_draft.md`** (markdown source), built to `reports/interim_report_draft.docx` by `reports/build_docx.py` and to `reports/interim_report_draft.pdf` by `reports/build_pdf.py`. No `.tex`.
- On disk but **untracked** (not committed): `reports/Interim Report v4.md` and `reports/interim_report_v3.docx`. v4 is the version whose Figure 7 caption matches the one quoted above. I left both untouched.

---

## 7. Could not run / caveats

- **Item 1 as a newly trained arm: not run, by design.** The arm already exists, pre-registered under `m2-arms-frozen` and scored at the unlock (§0). Retraining it would have produced a second, post-hoc copy of a pre-registered result. Every number above comes from the saved predictions.
- **Free-40% per-district 7-d MAE** was not computed (1c was read as the locked 60%). Free-40% per-district all-lead MAE is in `runs/odisha_m2_adapt.csv`: Baleswar 7.8 [5.5, 10.2], Bolangir 9.4 [8.1, 10.6].
- **CI status after today's commits**: the D-037 commits were pushed after this file was written, so their CI result is not recorded here (`gh run list --branch main`).
- **Ethics outcome and labelling-tool screenshot**: not in the repo or the vault (6c, 6d).
- **M1 held-out results**: do not exist yet (6f).
- **`runs/` is git-ignored**, so the post-hoc CSVs are local only. They regenerate deterministically from the saved predictions.

---

## Appendix: `docs/LABELLING_PROTOCOL.md` (verbatim)

# Odisha hand-labelling protocol (P1b)

Version 1, 19 Nov 2026. Frozen with `protocol-v1` (30 Nov). Decisions: D-018 (what is labelled),
D-020 (field unit), D-025 (sampling design). Written before any field was labelled.

This set is the only direct measurement of harvest dates in Odisha. It is the test set for M2
transfer and the reference that validates the radar harvest detector, so it has to be sampled and
recorded in a way that can be defended rather than in whatever way is quickest.

## 1. What is labelled

For each sampled field, in the **2025–26 kharif season**, the labeller records:

| Field | Values |
|---|---|
| `rice` | `yes` / `no` / `unsure` — was this field a kharif (monsoon) rice field in 2025? |
| `last_green` | date of the last image where the field is clearly a standing green crop |
| `first_brown` | date of the first image where the field is clearly harvested |
| `status` | `ok`, `not_rice`, `never_green`, `too_cloudy`, `cant_tell`, `not_a_field` |
| `notes` | free text |

The harvest label is the **interval** `(last_green, first_brown]`, not a single day. The point
estimate used in evaluation is the midpoint; the interval width is kept and reported, because it
is the precision floor on every Odisha error figure we quote.

### What counts as harvested

Harvested, in Sentinel-2 true colour at 10 m, is a **field-wide change from green to a uniform
pale brown/grey**, where the change:

- covers most of the polygon, not a strip or a corner;
- persists in the next available clear image (a one-image flicker is cloud shadow, haze or a
  mis-registration, not a harvest);
- is not accompanied by the field turning dark and smooth, which is standing water (flooding or
  re-puddling for a second crop), coded in `notes` and not treated as harvest.

The field-mean NDVI curve shown next to the chips should fall across the same interval. If the
chips say harvested and NDVI does not fall (or the reverse), the field is `cant_tell` — a
disagreement is a sign that the polygon does not match what is on the ground.

### Status codes

- `ok` — a harvest interval was identified. The only rows used as harvest labels.
- `not_rice` — a crop, but not kharif rice (`rice = no`). Kept: it validates the rice mask (D-021).
- `never_green` — bare or fallow all season; no harvest to label. Kept for M4.
- `too_cloudy` — fewer than two clear images in the Nov–Jan harvest window, or a gap longer than
  25 days spanning the change. Kept, with the gap recorded, so cloud-driven exclusion is reported
  rather than silent.
- `cant_tell` — clear images exist but the labeller cannot call it (mixed polygon, chips and NDVI
  disagree, change too gradual).
- `not_a_field` — the polygon is not farmland (FTW false positive, D-020 says ~2–3% of these).

**Never guess.** `cant_tell` costs one row; a guessed date silently biases the test set. The
dissertation reports the full code distribution, so unusable fields are evidence, not failure.

## 2. Sampling design (D-025)

Sampling frame: `data/processed/fields.parquet` — FTW polygons ≥ 0.1 ha in Bolangir and Baleswar.
No land-cover or rice filter is applied to the frame (D-020), so the frame includes non-fields.

Two strata, both drawn with a fixed seed from the same candidate pool, district-balanced and
spread over the 5 km blocks of the registry:

- **Stratum U (uniform, ~100 fields).** Drawn at random within district × field-size tercile ×
  spatial block. This is a probability sample of the frame, so it is the stratum that supports
  unbiased statements: rice prevalence, FTW false-positive rate, the share of fields too cloudy
  to label.
- **Stratum K (kharif-signature, ~100 fields).** Drawn the same way, but restricted to fields
  whose **Sentinel-2 NDVI** series shows a monsoon crop (green in Sep–Oct, brown by Jan). Its
  purpose is to buy enough harvest dates: Open-SARice suggests only ~20% of Bolangir fields are
  rice, so a uniform-only sample of 200 would yield very few Bolangir harvest dates.

**What actually happened (19 Nov 2026, after the pull).** The kharif criterion is
non-selective here: 88% of Bolangir and 94% of Baleswar pool fields pass it, as do 91% of the
fields drawn into stratum U, and the two strata match on every covariate. So the 200 fields are
**effectively one near-uniform sample** and are analysed that way: pooled for the headline, split
by stratum only as a check (D-025, amended). The reason is that an NDVI rise and fall marks *any*
monsoon crop, not rice — which is exactly why the `rice` tick below carries more weight than
originally planned. Cloud is also a smaller problem than feared: no pool field had fewer than 4
clear Sentinel-2 images (median 37–39).

Held out: after labelling, a fixed 60% of `ok` rows (seeded, stratum- and district-balanced) is
locked for final evaluation; 40% is available for M2 fine-tuning and conformal recalibration
(D-018). The lock is a column in the output, written before any model sees the labels.

## 3. Self-agreement

20 of the 200 fields are shown a second time, at the end of the queue, re-coded under new ids so
the labeller does not recognise them. This gives, over ~20 pairs:

- agreement on `rice` and on `status`;
- the distribution of `|midpoint1 − midpoint2|` in days, reported as the **labeller's own noise
  floor** alongside every Odisha MAE.

Only the first labelling of a repeated field enters the test set, so the repeats do not
double-weight those fields.

## 4. Procedure

1. Run `scripts/odisha_label_tool.py` (chips and NDVI are pre-generated; the tool is offline HTML).
2. Open `data/interim/odisha_labels/index.html`.
3. For each field: read the NDVI curve, then step through the chip strip. Tick `rice`, then click
   the **last clear green** chip and the **first clear brown** chip, or pick a status code.
4. Progress is saved in the browser (localStorage) after every action; the queue can be left and
   resumed. Download the CSV at the end of each session to
   `data/interim/odisha_labels/labels_<date>.csv`.
5. Do not look at any model output, the rice mask, or the radar curves while labelling.
6. Label in sessions of at most ~60 fields; fatigue shows up as drift towards the middle of the
   strip. Record the session boundaries (the CSV timestamps each row), so drift can be checked.

## 5. Known limitations (state these in the dissertation)

- **Precision floor.** Sentinel-2 revisit is 5 days and Nov–Jan in coastal Odisha is cloudy, so a
  typical interval is 5–15 days wide. Odisha MAEs below the mean interval half-width are not
  meaningful.
  *Measured (20 Nov 2026, after labelling).* Intervals came out narrower than that — median 5
  days, mean 4.6, so a 2.3-day half-width. But self-agreement (§3) is worse: mean
  `|midpoint₁ − midpoint₂|` is 8.8 days (6.1 excluding one 49-day pair). **The floor to quote is
  the self-agreement figure, ~6–9 days, not the interval half-width**, because it bounds the
  labels' accuracy and not just their stated precision.
- **One labeller, no expert.** Eashwar is not an agronomist and has not visited the fields.
  Self-agreement measures consistency, not correctness; there is no inter-rater estimate.
- **Interpreting imagery, not ground truth.** The label is what a 10 m optical image shows, which
  is a proxy for "harvested and workable". M3's workability window is a different quantity.
- **Polygon error is label error.** A merged or split FTW polygon can mix two fields harvested
  weeks apart; the `cant_tell` and `notes` fields are where that shows up.
- **Stratum K is selected on visible phenology** (§2).
- **One season only** (2025–26), so season-to-season variation in Odisha is not measured. The
  2026–27 replay has no hand labels at all (D-018).
