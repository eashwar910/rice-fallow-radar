"""P2 step 4 (D-038): temporal CNN and LSTM for M1, with and without self-supervised pretraining.

Same dev rows, same five neighbour-group folds and the same pooling (D-030) and Mondrian CQR
(D-032, rule 1: calibration rows from an inner group-disjoint split of each fold's training rows)
as the LightGBM arms, so every number here is directly comparable with
`runs/sickle_m1_lightgbm.csv` and `runs/sickle_m1_conformal.csv`. Six arms:

    tcnn / lstm        trained from scratch on the S1+S2 grid      (`m1_deep`)
    tcnn-ssl           TempCNN whose encoder was first pretrained on unlabelled windows
    ... s1+s2+cal      the same with the LightGBM calendar block joined to the head

Pretraining is redone for every training set (each outer fold, and each fold's inner calibration
split), on the 600 unlabelled Odisha pseudo-pull fields plus that training set's SICKLE samples
only. The locked test groups are never read. Usage:
    uv run python scripts/sickle_m1_deep.py
Writes runs/sickle_m1_deep.csv (point MAE), _conformal.csv, _pairs.csv and _rows.parquet.
"""

import os

# torch and LightGBM each load their own libomp on macOS; with both multi-threaded the process
# segfaults (exit 139). One OpenMP thread each is free here: LightGBM already runs n_jobs=1 and
# the networks are tiny. Must be set before either library is imported.
os.environ.setdefault("OMP_NUM_THREADS", "1")

import sys  # noqa: E402
from pathlib import Path

import numpy as np
import pandas as pd

from rice_fallow_radar.eval import splits
from rice_fallow_radar.features import sickle_m1 as F
from rice_fallow_radar.ingest import sickle
from rice_fallow_radar.models import m1_baselines as B
from rice_fallow_radar.models import m1_conformal as C
from rice_fallow_radar.models import m1_deep as D
from rice_fallow_radar.models import m1_lightgbm as L

FEAT = Path("data/processed/sickle_m1_features.parquet")
S1 = Path("data/interim/sickle_s1_series.parquet")
S2 = Path("data/interim/sickle_s2_series.parquet")
OD = Path("data/interim/odisha_pseudo")
LGBM_ROWS = Path("runs/sickle_m1_lightgbm_rows.parquet")
RESULTS = Path("runs/sickle_m1_deep.csv")
ARMS = {  # name: (network, calendar block in the head, pretrained encoder)
    "tcnn s1+s2": ("tcnn", False, False),
    "tcnn s1+s2+cal": ("tcnn", True, False),
    "tcnn-ssl s1+s2": ("tcnn", False, True),
    "tcnn-ssl s1+s2+cal": ("tcnn", True, True),
    "lstm s1+s2": ("lstm", False, False),
    "lstm s1+s2+cal": ("lstm", True, False),
}
# LightGBM references from the published ablation, same rows and folds
REFS = ["calendar-4", "calendar-4+pool", "base+s1+pool", "s1+s2+pool", "base+s1+s2+pool"]
REF = "calendar-4+pool"


def dev_rows() -> pd.DataFrame:
    feats = pd.read_parquet(FEAT)
    dev_ids = splits.dev_test(sickle.exact_labels())[0].UNIQUE_ID
    dev = feats[feats.unique_id.isin(dev_ids)].reset_index(drop=True)
    dev["shared_date"] = F.shared_harvest_date(dev)
    return dev


def trunks_for(ids, sk, od) -> list[dict]:
    x, y = D.pretrain_corpus(od, sk, ids)
    return [D.pretrain(x, y, s) for s in D.SEEDS]


def mae_table(name: str, df: pd.DataFrame, cols: list[str]) -> list[dict]:
    out = []
    for m in cols:
        mae, lo, hi = B.bootstrap_mae(df[m] - df.lead, df.group)
        out.append(dict(subset=name, n=len(df), model=m, mae=mae, lo=lo, hi=hi))
    return out


def subsets(df: pd.DataFrame):
    yield "all leads", df
    for h, (lo, hi) in F.LEAD_BUCKETS.items():
        yield f"lead {h}d ({lo}-{hi})", df[df.lead.between(lo, hi)]
    for shared, g in df.groupby("shared_date"):
        yield ("shared-date plots" if shared else "unique-date plots"), g


def main() -> None:
    dev = dev_rows()
    lgbm = pd.read_parquet(LGBM_ROWS)
    dev = dev.merge(lgbm[["unique_id", "as_of", *REFS]], on=["unique_id", "as_of"], how="left")
    assert dev[REFS].notna().all().all(), "LightGBM rows do not match the dev rows"
    sk = D.sickle_obs(pd.read_parquet(S1), pd.read_parquet(S2))
    od = D.odisha_obs(pd.read_parquet(OD / "s1.parquet"), pd.read_parquet(OD / "s2.parquet"))
    x = D.sequences(dev.unique_id, dev.as_of, *sk)
    cal = {True: D.calendar(dev, sorted(dev.season.unique())), False: np.zeros((len(dev), 0), "f4")}
    fold = splits.assign_folds(dev)
    print(f"dev {dev.unique_id.nunique()} samples / {dev.group.nunique()} groups, {len(dev)} rows")

    for k in sorted(fold.unique()):
        tr_all, te = dev[fold != k], dev[fold == k]
        inner = splits.assign_folds(tr_all, n=3, seed=splits.SEED + 1)
        tr, cb = tr_all[inner != 0], tr_all[inner == 0]
        assert not set(cb.group) & (set(tr.group) | set(te.group)), "calibration groups leak"
        pre_all = trunks_for(tr_all.unique_id.unique(), sk, od)
        pre_tr = trunks_for(tr.unique_id.unique(), sk, od)
        for arm, (kind, use_cal, ssl) in ARMS.items():
            c = cal[use_cal]
            # point model: all of the fold's training rows, like the LightGBM arms
            nets = D.fit(tr_all, x[tr_all.index], c[tr_all.index], kind, pre_all if ssl else None)
            q = D.predict(nets, x[te.index], c[te.index])
            dev.loc[te.index, [f"{arm} q_lo", arm, f"{arm} q_hi"]] = q
            # interval model: rule 1, trained without the calibration groups
            nets = D.fit(tr, x[tr.index], c[tr.index], kind, pre_tr if ssl else None)
            pc, acc_c = C.pooled(cb, D.predict(nets, x[cb.index], c[cb.index]))
            pt, acc_t = C.pooled(te, D.predict(nets, x[te.index], c[te.index]))
            tbl = C.offsets_by_stratum(pc[:, 0], pc[:, 2], cb.lead.to_numpy(), C.acc_stratum(acc_c))
            w = C.widen(pt, C.apply_offsets(tbl, C.acc_stratum(acc_t)))
            dev.loc[te.index, [f"{arm} ivl_lo", f"{arm} ivl_hi"]] = w[:, [0, 2]]
            print(f"  fold {k} {arm:<20} MAE {np.abs(q[:, 1] - te.lead).mean():5.2f}", flush=True)

    for arm in ARMS:
        dev[arm + "+pool"] = L.pool_predictions(dev, dev[arm]).pooled
    arms = [a for arm in ARMS for a in (arm, arm + "+pool")]
    cols = arms + REFS

    res = pd.DataFrame([r for name, g in subsets(dev) for r in mae_table(name, g, cols)])
    res[["mae", "lo", "hi"]] = res[["mae", "lo", "hi"]].round(2)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(RESULTS, index=False)

    ivl = []
    for name, g in subsets(dev):
        for arm in ARMS:
            lo, hi = g[f"{arm} ivl_lo"], g[f"{arm} ivl_hi"]
            cov, c_lo, c_hi = B.bootstrap_mean(((lo <= g.lead) & (g.lead <= hi)) * 1.0, g.group)
            ivl.append(
                dict(
                    model=arm + "+pool",
                    subset=name,
                    n=len(g),
                    coverage=round(100 * cov, 1),
                    cov_lo=round(100 * c_lo, 1),
                    cov_hi=round(100 * c_hi, 1),
                    mean_width=round(float((hi - lo).mean()), 2),
                )
            )
    ivl = pd.DataFrame(ivl)
    ivl.to_csv(RESULTS.with_name(RESULTS.stem + "_conformal.csv"), index=False)

    pairs = []
    for name, g in subsets(dev):
        for a in arms + REFS[2:]:
            ref = REF if a.endswith("+pool") else "calendar-4"
            gap, lo, hi = B.bootstrap_mean((g[a] - g.lead).abs() - (g[ref] - g.lead).abs(), g.group)
            pairs.append(
                dict(
                    subset=name,
                    model=a,
                    ref=ref,
                    diff=round(gap, 2),
                    lo=round(lo, 2),
                    hi=round(hi, 2),
                )
            )
    for a in ("tcnn-ssl s1+s2+pool", "tcnn-ssl s1+s2+cal+pool"):  # what pretraining buys
        ref = a.replace("-ssl", "")
        gap, lo, hi = B.bootstrap_mean(
            (dev[a] - dev.lead).abs() - (dev[ref] - dev.lead).abs(), dev.group
        )
        pairs.append(
            dict(
                subset="all leads",
                model=a,
                ref=ref,
                diff=round(gap, 2),
                lo=round(lo, 2),
                hi=round(hi, 2),
            )
        )
    pairs = pd.DataFrame(pairs)
    pairs.to_csv(RESULTS.with_name(RESULTS.stem + "_pairs.csv"), index=False)

    keep = ["unique_id", "group", "season", "year", "as_of", "harvest", "lead", "shared_date"]
    q_cols = [c for c in dev if c.endswith((" q_lo", " q_hi", " ivl_lo", " ivl_hi"))]
    dev[keep + arms + q_cols].to_parquet(RESULTS.with_name(RESULTS.stem + "_rows.parquet"))

    piv = res.assign(v=res.apply(lambda r: f"{r.mae:5.2f} [{r.lo:.2f}, {r.hi:.2f}]", axis=1))
    print("\nout-of-fold MAE (d), 95% CI over neighbour groups, dev only:\n")
    print(
        piv.pivot(index="model", columns="subset", values="v")[
            [
                "all leads",
                "lead 7d (4-10)",
                "lead 14d (11-17)",
                "lead 21d (18-24)",
                "unique-date plots",
                "shared-date plots",
            ]
        ]
        .loc[cols]
        .to_string()
    )
    print("\npooled + by n_acc CQR, all leads:\n")
    print(ivl[ivl.subset == "all leads"].to_string(index=False))
    print("\npaired |error| differences (negative = better than the reference):\n")
    print(pairs[pairs.subset.isin(["all leads", "unique-date plots"])].to_string(index=False))
    print(f"\nwrote {RESULTS}")


if __name__ == "__main__":
    sys.exit(main())
