"""D-039 post-hoc control on the SICKLE locked set: why the frozen intervals missed.

Chosen *after* the single unlock (D-038) showed the frozen cross-conformal rule covering 100% for
`calendar-4+pool` and 63.7% for `base+s1+pool`. It carries no confirmatory weight and changes no
frozen number. It tests one explanation: the offsets are estimated on the five fold models but
were applied to a model refit on all dev, whose quantiles behave differently. Here the fold models
themselves predict the locked rows (the CV+ construction of Barber et al., 2021, approximated by
averaging the five widened intervals), with the same offsets.
Usage:  uv run python scripts/sickle_m1_posthoc.py  ->  runs/sickle_m1_posthoc_intervals.csv
"""

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")  # see sickle_m1_unlock.py

import json  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sickle_m1_unlock import CONFIG, FEAT, cqr_offsets, interval, lgbm_cols  # noqa: E402

from rice_fallow_radar.eval import splits  # noqa: E402
from rice_fallow_radar.ingest import sickle  # noqa: E402
from rice_fallow_radar.models import m1_baselines as B  # noqa: E402
from rice_fallow_radar.models import m1_conformal as C  # noqa: E402

OUT = Path("runs/sickle_m1_posthoc_intervals.csv")


def main() -> None:
    cfg = json.loads(CONFIG.read_text())
    feats = pd.read_parquet(FEAT)
    dev_lab, lock_lab = splits.dev_test(sickle.exact_labels())
    dev = feats[feats.unique_id.isin(dev_lab.UNIQUE_ID)].reset_index(drop=True)
    test = feats[feats.unique_id.isin(lock_lab.UNIQUE_ID)].reset_index(drop=True)
    season = pd.CategoricalDtype(sorted(dev.season.unique()))
    for df in (dev, test):
        df["season_cat"] = df.season.astype(season)
    fold = splits.assign_folds(dev)
    rows = []
    for arm in cfg["intervals"]["lightgbm"]:
        cols = lgbm_cols(dev, cfg["lightgbm"][arm.removesuffix("+pool")])
        table = cqr_offsets(dev, cols, fold)
        variants = {
            "frozen: refit on all dev": interval(
                test, C.predict(C.fit(dev, cols), test, cols), table
            ),
            "post-hoc: fold models (CV+)": np.mean(
                [
                    interval(test, C.predict(C.fit(dev[fold != k], cols), test, cols), table)
                    for k in sorted(fold.unique())
                ],
                axis=0,
            ),
        }
        for name, w in variants.items():
            c = ((w[:, 0] <= test.lead) & (test.lead <= w[:, 2])).astype(float)
            cov, lo, hi = B.bootstrap_mean(c, test.group)
            rows.append(
                dict(
                    model=arm,
                    variant=name,
                    coverage=100 * cov,
                    lo=100 * lo,
                    hi=100 * hi,
                    mean_width=float((w[:, 2] - w[:, 0]).mean()),
                )
            )
    res = pd.DataFrame(rows).round(1)
    res.to_csv(OUT, index=False)
    print(res.to_string(index=False))


if __name__ == "__main__":
    sys.exit(main())
