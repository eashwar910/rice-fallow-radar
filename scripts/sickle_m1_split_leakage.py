"""D-022's planned leakage experiment (D-038, decision 5): how much do leaky splits flatter M1?

Same model, same dev rows, only the split changes, from leakiest to strictest:

    random rows        a sample's weekly issue dates land on both sides
    sample             a sample's rows stay together, but the same plot's other year may not
    plot               a plot's samples stay together, but its neighbours may not
    neighbour group    the published M1 split (D-022)
    official           SICKLE's own train/val split, restricted to dev samples (val is small)

The locked test groups are excluded from every scheme, including the official one, so this
experiment reads none of them. Inner hyperparameter tuning always uses neighbour-group folds
(`m1_lightgbm._tune`); only the outer split varies, which is what decides the leakage.
Usage:  uv run python scripts/sickle_m1_split_leakage.py  ->  runs/sickle_m1_split_leakage.csv
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, StratifiedGroupKFold

from rice_fallow_radar.eval import splits
from rice_fallow_radar.features import sickle_m1 as F
from rice_fallow_radar.ingest import sickle
from rice_fallow_radar.models import m1_baselines as B
from rice_fallow_radar.models import m1_lightgbm as L

FEAT = Path("data/processed/sickle_m1_features.parquet")
RESULTS = Path("runs/sickle_m1_split_leakage.csv")
ARMS = {"calendar-4": ("base",), "base+s1": ("base", "s1"), "all": ("base", "s1", "weather", "s2")}


def grouped(dev: pd.DataFrame, by: str) -> pd.Series:
    per = dev.drop_duplicates("unique_id")
    cv = StratifiedGroupKFold(splits.N_FOLDS, shuffle=True, random_state=splits.SEED)
    fold = pd.Series(np.nan, index=dev.index)
    for k, (_, te) in enumerate(cv.split(per, per.season, per[by])):
        fold[dev.unique_id.isin(per.unique_id.iloc[te]).to_numpy()] = k
    return fold


def main() -> None:
    labels = sickle.exact_labels()
    dev_lab = splits.dev_test(labels)[0]
    feats = pd.read_parquet(FEAT)
    dev = feats[feats.unique_id.isin(dev_lab.UNIQUE_ID)].reset_index(drop=True)
    dev["season_cat"] = dev.season.astype("category")
    official = dev.unique_id.map(dev_lab.set_index("UNIQUE_ID").SPLIT)
    rows = pd.Series(np.nan, index=dev.index)
    for k, (_, te) in enumerate(
        KFold(splits.N_FOLDS, shuffle=True, random_state=splits.SEED).split(dev)
    ):
        rows.iloc[te] = k
    schemes = {
        "random rows": rows,
        "sample": grouped(dev, "unique_id"),
        "plot": grouped(dev, "plot_id"),
        "neighbour group": splits.assign_folds(dev),
        "official": (official == "train").astype(int),  # fold 0 = val, the only one scored
    }
    val = official == "val"
    print(f"dev {dev.unique_id.nunique()} samples; official val {dev[val].unique_id.nunique()}")

    pred = {}
    for scheme, fold in schemes.items():
        for arm, blocks in ARMS.items():
            cols = F.block_columns(dev, blocks) + ["season_cat"]
            p, _ = L.oof_predict(dev, cols, fold)
            pred[scheme, arm] = p
            pred[scheme, arm + "+pool"] = L.pool_predictions(dev, p).pooled.to_numpy()
            print(f"  {scheme:<16} {arm:<11} MAE {np.abs(p - dev.lead).mean():5.2f}", flush=True)

    out = []
    for (scheme, arm), p in pred.items():
        on = val if scheme == "official" else pd.Series(True, index=dev.index)
        err = np.abs(p - dev.lead)[on]
        mae, lo, hi = B.bootstrap_mean(err, dev.group[on])
        # paired against the strict split on the same rows: positive = the leaky split flatters
        strict = np.abs(pred["neighbour group", arm] - dev.lead)[on]
        gap, glo, ghi = B.bootstrap_mean(strict - err, dev.group[on])
        out.append(
            dict(
                scheme=scheme,
                model=arm,
                rows=int(on.sum()),
                mae=mae,
                lo=lo,
                hi=hi,
                flattery=gap,
                flattery_lo=glo,
                flattery_hi=ghi,
            )
        )
    res = pd.DataFrame(out).round(2)
    res.to_csv(RESULTS, index=False)
    print("\nMAE (d) by split; flattery = strict-split MAE minus this split's, same rows:\n")
    print(res.to_string(index=False))
    print(f"\nwrote {RESULTS}")


if __name__ == "__main__":
    sys.exit(main())
