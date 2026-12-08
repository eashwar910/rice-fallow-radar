"""POST-HOC CONTROLS (D-037), added at the examiner-review stage, after the single unlock.

Nothing here trains or re-scores a model: every number is read from predictions already saved by
`odisha_m2_adapt.py` (free 40%), `odisha_m2_final.py` (locked 60%, CSISA) and
`sickle_m1_lightgbm.py` (SICKLE dev). What is new is which statistics are taken from them:

* signed bias per horizon (pred - label midpoint) for the requested arms;
* three paired arm-vs-arm differences on the locked 60% that the frozen script did not compute;
* practical accuracy (share within +-3/7/14 d of the label midpoint; 7-d interval-width spread);
* pooled-vs-unpooled paired differences on SICKLE dev (D-030).

CIs use the frozen bootstrap (`B.bootstrap_mean`, n = 2000 resamples, seed 0), resampling the
0.05-degree Odisha blocks (~5 km), SICKLE neighbour groups, or CSISA villages.
Usage:
    uv run python scripts/odisha_m2_posthoc.py
Writes runs/odisha_m2_posthoc_*.csv.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from rice_fallow_radar.eval import interval_scoring as S
from rice_fallow_radar.features import sickle_m1 as F
from rice_fallow_radar.models import m1_baselines as B

RUNS = Path("runs")
OUT = RUNS / "odisha_m2_posthoc"
BIAS_ARMS = ["in-region s1+s2", "in-region base+s1+s2", "few s1+s2", "few base+s1+s2"]
PAIRS = [
    ("few s1+s2", "in-region s1+s2"),
    ("few base+s1+s2", "in-region base+s1+s2"),
    ("few s1+s2", "pseudo base+s1+s2"),
]
PRACTICAL = ["few s1+s2", "in-region s1+s2", "few base+s1+s2", "zero-shot M1"]


def subsets(df: pd.DataFrame, districts: bool = False):
    yield "all leads", df
    if districts:
        for d, g in df.groupby("district"):
            yield f"district {d}", g
            for h, (lo, hi) in F.LEAD_BUCKETS.items():
                yield f"district {d} lead {h}d", g[g.lead.between(lo, hi)]
    for h, (lo, hi) in F.LEAD_BUCKETS.items():
        yield f"lead {h}d", df[df.lead.between(lo, hi)]


def signed(df: pd.DataFrame, arm: str) -> np.ndarray:
    return df[f"{arm} pred"].to_numpy() - ((df.lead_lo + df.lead_hi) / 2).to_numpy()


def bias_table(df: pd.DataFrame, where: str, grp: str) -> pd.DataFrame:
    out = []
    for s, g in subsets(df, districts=where == "locked 60%"):
        for a in BIAS_ARMS:
            e = signed(g, a)
            m, b = B.bootstrap_mean(np.abs(e), g[grp]), B.bootstrap_mean(e, g[grp])
            out.append(dict(set=where, subset=s, arm=a, n=len(g), mae=m[0], mae_lo=m[1],
                            mae_hi=m[2], bias=b[0], bias_lo=b[1], bias_hi=b[2]))  # fmt: skip
    return pd.DataFrame(out)


def main() -> None:
    locked = pd.read_parquet(RUNS / "odisha_m2_final_rows.parquet")
    free = pd.read_parquet(RUNS / "odisha_m2_adapt_rows.parquet")
    csisa = pd.read_parquet(RUNS / "odisha_m2_final_csisa_rows.parquet")
    csisa = csisa.assign(lead_lo=csisa.lead - 7, lead_hi=csisa.lead + 7)  # headline tau = 7
    assert locked.eval_lock.all() and not free.eval_lock.any()

    bias = pd.concat([bias_table(locked, "locked 60%", "block"),
                      bias_table(free, "free 40% (dev CV)", "block"),
                      bias_table(csisa, "CSISA tau=7", "block")])  # fmt: skip

    pairs = []
    for s, g in subsets(locked):
        for x, y in PAIRS:
            ex, ey = (S.midpoint_error(g[f"{a} pred"], g.lead_lo, g.lead_hi) for a in (x, y))
            d = B.bootstrap_mean(ex - ey, g.block)
            pairs.append(dict(subset=s, comparison=f"{x} - {y}", diff=d[0], lo=d[1], hi=d[2]))
    pairs = pd.DataFrame(pairs)

    prac = []
    for h in (7, 14):
        lo, hi = F.LEAD_BUCKETS[h]
        g = locked[locked.lead.between(lo, hi)]
        for a in PRACTICAL:
            e = np.abs(signed(g, a))
            row = dict(horizon=f"{h}d", arm=a, n=len(g))
            for k in (3, 7, 14):
                p = B.bootstrap_mean((e <= k).astype(float), g.block)
                row |= {f"within_{k}": 100 * p[0], f"within_{k}_lo": 100 * p[1],
                        f"within_{k}_hi": 100 * p[2]}  # fmt: skip
            w = (g[f"{a} hi"] - g[f"{a} lo"]).to_numpy()
            row |= dict(
                width_mean=w.mean(), width_median=np.median(w), width_p90=np.quantile(w, 0.9)
            )
            prac.append(row)
    prac = pd.DataFrame(prac)

    dev = pd.read_parquet(RUNS / "sickle_m1_lightgbm_rows.parquet")
    pool = []
    for s, g in subsets(dev):
        for arm in ("calendar-4", "all"):
            raw, pld = (np.abs(g[c] - g.lead).to_numpy() for c in (arm, arm + "+pool"))
            d = B.bootstrap_mean(raw - pld, g.group)
            pool.append(dict(subset=s, arm=arm, n=len(g), mae_unpooled=raw.mean(),
                             mae_pooled=pld.mean(), diff=d[0], lo=d[1], hi=d[2]))  # fmt: skip
    pool = pd.DataFrame(pool)

    for name, t in (("bias", bias), ("pairs", pairs), ("practical", prac), ("pooling", pool)):
        t.round(2).to_csv(f"{OUT}_{name}.csv", index=False)
        print(f"\n{name}\n{t.round(1).to_string(index=False)}")


if __name__ == "__main__":
    sys.exit(main())
