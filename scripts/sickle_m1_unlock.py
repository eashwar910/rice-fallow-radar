"""The single unlock of the SICKLE locked test set (D-038). Every M1 arm is scored exactly once.

What is scored, how, and which number is the headline are fixed in `configs/m1_arms.json`, frozen
at git tag `m1-arms-frozen` before this script first read a locked label. The script refuses to
run unless that tag is an ancestor of HEAD and refuses to overwrite an earlier unlock.

* Point arms: every model is refit on **all dev rows** (tuned inside dev, as in development) and
  predicts the 64 locked samples; pooling (D-030) runs on the locked rows' own issue dates.
* Intervals (decision 7, cross-conformal): the Mondrian offsets per accumulation stratum come
  from **dev out-of-fold** pooled quantiles, and are applied to the all-dev quantile models'
  pooled predictions on the locked rows.
* Year split (decision 4): train on one dev year, score the locked rows of the other year.
* CIs (decision 8): headline bootstrap over the 9 locked neighbour groups; plot bootstrap
  (27 plots) as a sensitivity; dev-OOF + locked combined as context only.

`--rehearse` runs the identical pipeline with dev fold 0 standing in for the locked set and
writes `runs/rehearsal_*`. It reads no locked row and exists so the one real run cannot fail.
"""

import json
import os
import subprocess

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

CONFIG = Path("configs/m1_arms.json")
TAG = "m1-arms-frozen"
FEAT = Path("data/processed/sickle_m1_features.parquet")
DEEP_ROWS = Path("runs/sickle_m1_deep_rows.parquet")
LGBM_ROWS = Path("runs/sickle_m1_lightgbm_rows.parquet")
S1 = Path("data/interim/sickle_s1_series.parquet")
S2 = Path("data/interim/sickle_s2_series.parquet")
OD = Path("data/interim/odisha_pseudo")


def guard(out: Path) -> None:
    ok = subprocess.run(["git", "merge-base", "--is-ancestor", TAG, "HEAD"]).returncode == 0
    assert ok, f"tag {TAG} is missing or not an ancestor of HEAD: freeze first"
    assert not out.exists(), f"{out} exists: the locked set has already been unlocked once"


def lgbm_cols(df: pd.DataFrame, blocks) -> list[str]:
    return F.block_columns(df, tuple(blocks)) + (["season_cat"] if "base" in blocks else [])


def cqr_offsets(dev: pd.DataFrame, cols: list[str], fold: pd.Series) -> pd.Series:
    """Mondrian offsets from dev out-of-fold pooled quantiles (cross-conformal)."""
    q = np.full((len(dev), 3), np.nan)
    for k in sorted(fold.unique()):
        te = fold == k
        q[te.to_numpy()] = C.predict(C.fit(dev[~te], cols), dev[te], cols)
    return offsets_from(dev, q)


def offsets_from(dev: pd.DataFrame, q: np.ndarray) -> pd.Series:
    p, acc = C.pooled(dev, q)
    return C.offsets_by_stratum(p[:, 0], p[:, 2], dev.lead.to_numpy(), C.acc_stratum(acc))


def interval(test: pd.DataFrame, q: np.ndarray, table: pd.Series) -> np.ndarray:
    p, acc = C.pooled(test, q)
    return C.widen(p, C.apply_offsets(table, C.acc_stratum(acc)))


def main(rehearse: bool) -> None:
    cfg = json.loads(CONFIG.read_text())
    out = Path("runs/rehearsal_sickle_m1_locked.csv" if rehearse else cfg["outputs"]["results"])
    if not rehearse:
        guard(out)
    feats = pd.read_parquet(FEAT)
    labels = sickle.exact_labels()
    dev_lab, lock_lab = splits.dev_test(labels)
    dev = feats[feats.unique_id.isin(dev_lab.UNIQUE_ID)].reset_index(drop=True)
    if rehearse:
        f0 = splits.assign_folds(dev) == 0
        test, dev = dev[f0].reset_index(drop=True), dev[~f0].reset_index(drop=True)
    else:
        test = feats[feats.unique_id.isin(lock_lab.UNIQUE_ID)].reset_index(drop=True)
    assert not set(test.unique_id) & set(dev.unique_id)
    season = pd.CategoricalDtype(sorted(dev.season.unique()))
    for df in (dev, test):
        df["season_cat"] = df.season.astype(season)
    # label-quality stratum, pre-stated: computed over dev + test samples together
    both = pd.concat([dev, test], ignore_index=True)
    test["shared_date"] = test.unique_id.isin(both.unique_id[F.shared_harvest_date(both)])
    fold = splits.assign_folds(dev)
    print(
        f"dev {dev.unique_id.nunique()} samples / test {test.unique_id.nunique()} samples, "
        f"{test.group.nunique()} groups, {test.plot_id.nunique()} plots, {len(test)} rows"
    )

    pred = pd.DataFrame(index=test.index)
    ivl = {}
    pred["seasonal_mean"] = B.seasonal_mean(dev, test)
    pred["vh_peak_rule"] = B.vh_peak_rule(dev, test)
    for arm, blocks in cfg["lightgbm"].items():
        cols = lgbm_cols(dev, blocks)
        m = L._fit(dev, cols, L._tune(dev, cols, splits.SEED), splits.SEED)
        pred[arm] = m.predict(test[cols])
        pred[arm + "+pool"] = L.pool_predictions(test, pred[arm]).pooled
        if arm + "+pool" in cfg["intervals"]["lightgbm"]:
            q = C.predict(C.fit(dev, cols), test, cols)
            ivl[arm + "+pool"] = interval(test, q, cqr_offsets(dev, cols, fold))
        print(f"  {arm:<20} MAE {np.abs(pred[arm + '+pool'] - test.lead).mean():5.2f}", flush=True)

    sk = D.sickle_obs(pd.read_parquet(S1), pd.read_parquet(S2))
    od = D.odisha_obs(pd.read_parquet(OD / "s1.parquet"), pd.read_parquet(OD / "s2.parquet"))
    xd, xt = (D.sequences(df.unique_id, df.as_of, *sk) for df in (dev, test))
    seasons = sorted(dev.season.unique())
    oof = pd.read_parquet(DEEP_ROWS)
    oof = dev[["unique_id", "as_of"]].merge(oof, on=["unique_id", "as_of"], how="left")
    trunks = [D.pretrain(*D.pretrain_corpus(od, sk, dev.unique_id.unique()), s) for s in D.SEEDS]
    for arm, (kind, use_cal, ssl) in cfg["deep"].items():
        cd, ct = (
            (D.calendar(dev, seasons), D.calendar(test, seasons))
            if use_cal
            else (np.zeros((len(dev), 0), "f4"), np.zeros((len(test), 0), "f4"))
        )
        q = D.predict(D.fit(dev, xd, cd, kind, trunks if ssl else None), xt, ct)
        pred[arm] = q[:, 1]
        pred[arm + "+pool"] = L.pool_predictions(test, pred[arm]).pooled
        qd = oof[[f"{arm} q_lo", arm, f"{arm} q_hi"]].to_numpy()
        ivl[arm + "+pool"] = interval(test, q, offsets_from(dev, qd))
        print(f"  {arm:<20} MAE {np.abs(pred[arm + '+pool'] - test.lead).mean():5.2f}", flush=True)

    for y in sorted(dev.year.unique()):  # decision 4: train one dev year, score the other
        tr, te = dev[dev.year == y], test.index[test.year != y]
        pred.loc[te, "year: seasonal_mean"] = B.seasonal_mean(tr, test.loc[te])
        for arm in cfg["year_split"]:
            cols = lgbm_cols(dev, cfg["lightgbm"][arm])
            pred.loc[te, f"year: {arm}"] = L._fit(
                tr, cols, L._tune(tr, cols, splits.SEED), splits.SEED
            ).predict(test.loc[te, cols])
    for arm in cfg["year_split"]:
        pred[f"year: {arm}+pool"] = L.pool_predictions(test, pred[f"year: {arm}"]).pooled

    subsets = {
        "all leads": test.index,
        **{f"lead {h}d": test.index[test.lead.between(*b)] for h, b in F.LEAD_BUCKETS.items()},
        "unique-date plots": test.index[~test.shared_date],
        "shared-date plots": test.index[test.shared_date],
        **{f"season {s}": g.index for s, g in test.groupby("season")},
    }
    rows, pairs, cover = [], [], []
    for sub, idx in subsets.items():
        g = test.loc[idx]
        for m in pred.columns:
            e = (pred.loc[idx, m] - g.lead).abs()
            mae, lo, hi = B.bootstrap_mean(e, g.group)
            _, plo, phi = B.bootstrap_mean(e, g.plot_id)
            rows.append(
                dict(
                    subset=sub,
                    model=m,
                    n=int(e.notna().sum()),
                    mae=mae,
                    lo=lo,
                    hi=hi,
                    plot_lo=plo,
                    plot_hi=phi,
                )
            )
        for m in pred.columns:
            if m.startswith("year:"):
                continue
            ref = cfg["headline"] if m.endswith("+pool") else cfg["headline"].removesuffix("+pool")
            if m == ref:
                continue
            d = (pred.loc[idx, m] - g.lead).abs() - (pred.loc[idx, ref] - g.lead).abs()
            gap, lo, hi = B.bootstrap_mean(d, g.group)
            _, plo, phi = B.bootstrap_mean(d, g.plot_id)
            primary = m == cfg["o1_primary"]["challenger"]
            pairs.append(
                dict(
                    subset=sub,
                    model=m,
                    ref=ref,
                    primary=primary,
                    diff=gap,
                    lo=lo,
                    hi=hi,
                    plot_lo=plo,
                    plot_hi=phi,
                )
            )
        for m, w in ivl.items():
            lo_, hi_ = w[idx.to_numpy(), 0], w[idx.to_numpy(), 2]
            c = ((lo_ <= g.lead) & (g.lead <= hi_)).astype(float)
            cov, clo, chi = B.bootstrap_mean(c, g.group)
            cover.append(
                dict(
                    subset=sub,
                    model=m,
                    coverage=100 * cov,
                    lo=100 * clo,
                    hi=100 * chi,
                    mean_width=float((hi_ - lo_).mean()),
                )
            )
    # context only: the headline and the O1 challenger over dev out-of-fold + test together
    ref = pd.read_parquet(LGBM_ROWS)
    for m in (cfg["headline"], cfg["o1_primary"]["challenger"]):
        dv = dev[["unique_id", "as_of", "lead", "group"]].merge(ref[["unique_id", "as_of", m]])
        e = pd.concat([(dv[m] - dv.lead).abs(), (pred[m] - test.lead).abs()])
        mae, lo, hi = B.bootstrap_mean(e, pd.concat([dv.group, test.group]))
        rows.append(
            dict(subset="context: dev OOF + test", model=m, n=len(e), mae=mae, lo=lo, hi=hi)
        )

    res = pd.DataFrame(rows).round(2)
    res.to_csv(out, index=False)
    pd.DataFrame(pairs).round(2).to_csv(out.with_name(out.stem + "_pairs.csv"), index=False)
    pd.DataFrame(cover).round(2).to_csv(out.with_name(out.stem + "_intervals.csv"), index=False)
    keep = ["unique_id", "plot_id", "group", "season", "year", "as_of", "harvest", "lead"]
    pd.concat([test[keep + ["shared_date"]], pred], axis=1).to_parquet(
        out.with_name(out.stem + "_rows.parquet")
    )
    v = res.assign(v=res.apply(lambda r: f"{r.mae:5.2f} [{r.lo:.2f}, {r.hi:.2f}]", axis=1))
    print("\nMAE (d), 95% CI over neighbour groups:\n")
    print(
        v[v.subset.isin(["all leads", "lead 7d", "lead 14d", "lead 21d"])]
        .pivot(index="model", columns="subset", values="v")
        .to_string()
    )
    p = pd.DataFrame(pairs).round(2)
    print("\nO1 primary comparison:\n")
    print(p[p.primary].to_string(index=False))
    print("\nintervals, all leads:\n")
    c = pd.DataFrame(cover).round(1)
    print(c[c.subset == "all leads"].to_string(index=False))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    sys.exit(main(rehearse="--rehearse" in sys.argv))
