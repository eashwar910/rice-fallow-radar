"""D-038 (decision 4): M1 on held-out SICKLE *years*, the wording of O1.

O1 says "MAE <= 7 days at the 14-day horizon on held-out SICKLE years", but the M1 folds hold out
neighbour groups, not years. SICKLE covers two years and most plots appear in both, so a pure year
split also puts the same plot on both sides. Two designs, dev split only:

    year            train on one year's dev samples, test on the other year's (plots shared)
    year x group    the same, and the test row's neighbour group is unseen too: for each of the
                    five neighbour-group folds k and each year Y, train on year Y outside fold k
                    and predict the other year inside fold k (each row predicted exactly once)

Arms: the seasonal-mean baseline, the headline `calendar-4` and the O1 challenger `base+s1`, raw
and pooled (D-030). Hyperparameters are tuned inside each training set as in `m1_lightgbm`.
Usage:  uv run python scripts/sickle_m1_years.py   ->  runs/sickle_m1_years.csv (+ _pairs.csv)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from rice_fallow_radar.eval import splits
from rice_fallow_radar.features import sickle_m1 as F
from rice_fallow_radar.ingest import sickle
from rice_fallow_radar.models import m1_baselines as B
from rice_fallow_radar.models import m1_lightgbm as L

FEAT = Path("data/processed/sickle_m1_features.parquet")
LGBM_ROWS = Path("runs/sickle_m1_lightgbm_rows.parquet")
RESULTS = Path("runs/sickle_m1_years.csv")
ARMS = {"calendar-4": ("base",), "base+s1": ("base", "s1")}


def predict(train: pd.DataFrame, test: pd.DataFrame, cols: list[str]) -> np.ndarray:
    params = L._tune(train, cols, splits.SEED)
    return L._fit(train, cols, params, splits.SEED).predict(test[cols])


def run(dev: pd.DataFrame, pairs: list[tuple[pd.Index, pd.Index]]) -> pd.DataFrame:
    """Predictions for every arm over (train index, test index) pairs that cover dev once."""
    out = pd.DataFrame(index=dev.index, dtype=float)
    for tr_i, te_i in pairs:
        tr, te = dev.loc[tr_i], dev.loc[te_i]
        assert not set(tr.unique_id) & set(te.unique_id)
        out.loc[te_i, "seasonal_mean"] = B.seasonal_mean(tr, te)
        for arm, blocks in ARMS.items():
            cols = F.block_columns(dev, blocks) + ["season_cat"]
            out.loc[te_i, arm] = predict(tr, te, cols)
    assert out.notna().all().all(), "a row was not predicted exactly once"
    for arm in ARMS:
        out[arm + "+pool"] = L.pool_predictions(dev, out[arm]).pooled
    return out


def main() -> None:
    feats = pd.read_parquet(FEAT)
    dev_ids = splits.dev_test(sickle.exact_labels())[0].UNIQUE_ID
    dev = feats[feats.unique_id.isin(dev_ids)].reset_index(drop=True)
    dev["season_cat"] = dev.season.astype("category")
    fold = splits.assign_folds(dev)
    years = sorted(dev.year.unique())
    designs = {
        "year": [(dev.index[dev.year == y], dev.index[dev.year != y]) for y in years],
        "year x group": [
            (dev.index[(dev.year == y) & (fold != k)], dev.index[(dev.year != y) & (fold == k)])
            for y in years
            for k in sorted(fold.unique())
        ],
    }
    ref = pd.read_parquet(LGBM_ROWS)
    cv = dev[["unique_id", "as_of"]].merge(ref, on=["unique_id", "as_of"], how="left")
    preds = {"group (published)": cv[["seasonal_mean", *ARMS, *(a + "+pool" for a in ARMS)]]}
    for name, p in designs.items():
        print(f"{name}: {len(p)} train/test splits", flush=True)
        preds[name] = run(dev, p)

    rows, pairs = [], []
    for design, p in preds.items():
        for sub, idx in {
            "all leads": dev.index,
            **{f"lead {h}d": dev.index[dev.lead.between(*b)] for h, b in F.LEAD_BUCKETS.items()},
            **{f"test year {y}": dev.index[dev.year == y] for y in years},
        }.items():
            g = dev.loc[idx]
            for m in p.columns:
                mae, lo, hi = B.bootstrap_mae(p.loc[idx, m] - g.lead, g.group)
                rows.append(
                    dict(design=design, subset=sub, n=len(g), model=m, mae=mae, lo=lo, hi=hi)
                )
            e = (p.loc[idx, "base+s1+pool"] - g.lead).abs() - (
                p.loc[idx, "calendar-4+pool"] - g.lead
            ).abs()
            gap, lo, hi = B.bootstrap_mean(e, g.group)
            pairs.append(dict(design=design, subset=sub, diff=gap, lo=lo, hi=hi))
    res = pd.DataFrame(rows).round(2)
    res.to_csv(RESULTS, index=False)
    pairs = pd.DataFrame(pairs).round(2)
    pairs.to_csv(RESULTS.with_name(RESULTS.stem + "_pairs.csv"), index=False)

    v = res.assign(v=res.apply(lambda r: f"{r.mae:5.2f} [{r.lo:.2f}, {r.hi:.2f}]", axis=1))
    for sub in ("all leads", "lead 14d"):
        print(f"\nMAE (d), {sub}, 95% CI over neighbour groups:\n")
        print(v[v.subset == sub].pivot(index="model", columns="design", values="v").to_string())
    print("\nbase+s1+pool - calendar-4+pool (negative = sensors help):\n")
    print(pairs.to_string(index=False))
    print(f"\nwrote {RESULTS}")


if __name__ == "__main__":
    sys.exit(main())
