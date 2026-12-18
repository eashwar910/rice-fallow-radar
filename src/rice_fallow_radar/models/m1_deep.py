"""Temporal CNN and LSTM for M1, with optional self-supervised pretraining (D-038).

The LightGBM arms read ~50 hand-built summaries of the series. These models read the series
itself, so they can learn curve shapes nobody wrote a feature for. Three design choices:

* **Fixed 5-day grid, carried forward, with a staleness channel.** S1 and S2 revisit irregularly
  and a convolution needs a regular axis. Each of the 24 steps holds the latest observation at or
  before that step's end (last-observation-carried-forward), plus how old that observation is and
  whether one fell inside the step. Carrying forward is causal by construction: unlike linear
  interpolation, it never needs a point after the step, so the grid at `as_of` reads nothing
  dated after `as_of` (`tests/test_leakage.py`). Lookback = 120 d, the same as the LightGBM rows.
* **TempCNN** (Pelletier, Webb & Petitjean, 2019, *Remote Sensing* 11:523): three 1-D
  convolutions over time, then a dense head; **LSTM** (Hochreiter & Schmidhuber, 1997) as the
  recurrent comparison, as in Mimić et al. (2025). Both are small (32 channels) because there are
  241 dev samples, and the architecture is fixed rather than tuned, like `m1_conformal.PARAMS`.
  The head outputs the 5/50/95% quantiles of days-to-harvest (pinball loss), with the outer two
  built as the median minus/plus a softplus so they cannot cross. The median is the point
  forecast (it minimises absolute error, the reported metric) and the outer pair is what CQR
  widens. `+cal` arms also feed the head the calendar block the LightGBM arms use.
* **Self-supervised pretraining by forecasting the series' own next 20 days.** The encoder first
  learns, from unlabelled windows, to predict the next four grid steps of S1 and S2. That task
  needs no harvest label, yet it is the skill harvest forecasting rests on (seeing a canopy
  decline coming). The unlabelled corpus is 600 Odisha fields that carry no hand label plus the
  model's own SICKLE training samples; the locked SICKLE groups and every SICKLE sample outside
  the model's training rows are excluded (`pretrain_corpus`). The idea is the predictive
  pretext of contrastive predictive coding (van den Oord et al., 2018) in its plainest form,
  regression rather than contrast. Then the whole network is fine-tuned on labelled rows.

Early stopping uses a group-disjoint 20% of the training rows, never the test or calibration
rows. Each fit is an average of `SEEDS` networks, since one 241-sample fit is noisy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as TF

from ..eval import splits
from ..features.sickle_m1 import LOOKBACK_D
from ..ingest.sickle import best_per_date

GRID_D = 5
T = LOOKBACK_D // GRID_D  # 24 steps
AHEAD = 4  # pretraining target: the next 4 steps (20 d)
# channel layout: [vh, vv, vh-vv, s1 staleness, s1 observed, ndvi, ndwi, mndwi, s2 staleness,
# s2 observed]. Values are put on a rough unit scale with fixed constants, not statistics fitted
# on the data, so nothing about the test rows can leak into the scaling.
VAL_IDX = [0, 1, 2, 5, 6, 7]
OBS_OF_VAL = [4, 4, 4, 9, 9, 9]
N_CH = 10
QUANTILES = (0.05, 0.5, 0.95)
Y_SCALE = 30.0
SEEDS = (0, 1, 2)
WIDTH = 32


# -- inputs -----------------------------------------------------------------------------------


def _by_key(df: pd.DataFrame, key: str, cols: list[str]) -> dict:
    """key -> (day numbers sorted, values) with same-day observations averaged."""
    d = df.assign(day=df.date.map(pd.Timestamp.toordinal)).groupby([key, "day"])[cols].mean()
    return {
        k: (g.index.get_level_values("day").to_numpy(), g.to_numpy(np.float32))
        for k, g in d.groupby(level=0)
    }


def _s1_vals(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(a=(df.vh_db + 17) / 4, b=(df.vv_db + 10) / 4, c=(df.vh_db - df.vv_db + 7) / 3)


def sickle_obs(s1: pd.DataFrame, s2: pd.DataFrame) -> tuple[dict, dict]:
    """Per-sample S1 and S2 observations, filtered exactly as `features.sickle_m1.build` does."""
    s1 = _s1_vals(s1[~s1.edge_clipped].dropna(subset=["vh_db", "vv_db"]))
    clear = s2[s2.clear & ~s2.edge_clipped].dropna(subset=["ndvi", "ndwi", "mndwi"])
    return (
        _by_key(s1, "unique_id", ["a", "b", "c"]),
        _by_key(best_per_date(clear), "unique_id", ["ndvi", "ndwi", "mndwi"]),
    )


def odisha_obs(s1: pd.DataFrame, s2: pd.DataFrame) -> tuple[dict, dict]:
    """Per-field Odisha observations; descending S1 only, as SICKLE is 96% descending (D-035)."""
    s1 = s1[(s1.orbit_pass == "DESCENDING") & (s1.n_valid > 0)].dropna(subset=["vh_db", "vv_db"])
    s2 = s2[s2.clear].dropna(subset=["ndvi", "ndwi", "mndwi"])
    return (
        _by_key(_s1_vals(s1), "field_id", ["a", "b", "c"]),
        _by_key(s2, "field_id", ["ndvi", "ndwi", "mndwi"]),
    )


def _grid(obs: tuple | None, as_of: int) -> np.ndarray:
    """(T, 5): values carried forward to each step end, staleness, observed-in-step flag.

    Only observations dated at or before `as_of` (and inside the lookback) are read.
    """
    out = np.zeros((T, 5), np.float32)
    out[:, 3] = 1.0  # staleness 1 = nothing seen in the lookback
    if obs is None:
        return out
    days, vals = obs
    keep = (days <= as_of) & (days > as_of - LOOKBACK_D)
    d, v = days[keep], vals[keep]
    if not len(d):
        return out
    ends = as_of - GRID_D * np.arange(T - 1, -1, -1)
    i = np.searchsorted(d, ends, side="right") - 1
    has = i >= 0
    age = ends[has] - d[i[has]]
    out[has, :3] = v[i[has]]
    out[has, 3] = age / LOOKBACK_D
    out[has, 4] = age < GRID_D
    return out


def sequences(keys, as_of, s1: dict, s2: dict) -> np.ndarray:
    """(n, N_CH, T) input tensor for each (key, as_of) pair."""
    days = [pd.Timestamp(a).toordinal() for a in as_of]
    return np.stack(
        [
            np.concatenate([_grid(s1.get(k), d), _grid(s2.get(k), d)], axis=1).T
            for k, d in zip(keys, days, strict=True)
        ]
    )


def calendar(rows: pd.DataFrame, seasons: list[str]) -> np.ndarray:
    """The LightGBM `base` block plus a season one-hot (LightGBM's `season_cat`)."""
    onehot = np.stack([(rows.season == s).to_numpy() for s in seasons], axis=1)
    return np.column_stack(
        [rows.days_since_season_start / 100, rows.doy_sin, rows.doy_cos, onehot]
    ).astype(np.float32)


def windows(obs: tuple[dict, dict], keys, every: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """Pretraining pairs: input grid at day d, target = the next AHEAD steps' grid at d + 20.

    Windows start 30 d into each series and stop when the target would run past its last scene.
    """
    ks, ds = [], []
    for k in keys:
        days = np.concatenate([o[k][0] for o in obs if k in o])
        span = range(int(days.min()) + 30, int(days.max()) - AHEAD * GRID_D + 1, every)
        ks += [k] * len(span)
        ds += list(span)
    now = [pd.Timestamp.fromordinal(d) for d in ds]
    later = [pd.Timestamp.fromordinal(d + AHEAD * GRID_D) for d in ds]
    return sequences(ks, now, *obs), sequences(ks, later, *obs)[:, :, -AHEAD:]


def pretrain_corpus(odisha: tuple[dict, dict], sickle: tuple[dict, dict], sickle_ids) -> tuple:
    """Unlabelled windows: every Odisha field, plus *only* the SICKLE samples given.

    Pass the model's own training samples. A SICKLE window's target can lie after harvest, so
    no test, calibration or locked sample may be in `sickle_ids`.
    """
    xo, yo = windows(odisha, sorted(set(odisha[0]) | set(odisha[1])))
    xs, ys = windows(sickle, list(sickle_ids))
    return np.concatenate([xo, xs]), np.concatenate([yo, ys])


# -- model ------------------------------------------------------------------------------------


class Net(nn.Module):
    def __init__(self, kind: str, n_cal: int, width: int = WIDTH, drop: float = 0.2):
        super().__init__()
        self.kind = kind
        if kind == "tcnn":
            layers, c = [], N_CH
            for _ in range(3):
                layers += [nn.Conv1d(c, width, 5, padding=2), nn.BatchNorm1d(width), nn.ReLU()]
                layers += [nn.Dropout(drop)]
                c = width
            self.trunk = nn.Sequential(*layers)
            rep = width * T
        else:
            self.trunk = nn.LSTM(N_CH, width, batch_first=True)
            rep = width
        self.pre = nn.Linear(rep, AHEAD * len(VAL_IDX))  # pretraining head only
        self.head = nn.Sequential(
            nn.Linear(rep + n_cal, 64), nn.ReLU(), nn.Dropout(drop), nn.Linear(64, 3)
        )

    def rep(self, x: torch.Tensor) -> torch.Tensor:
        if self.kind == "tcnn":
            return self.trunk(x).flatten(1)
        return self.trunk(x.transpose(1, 2))[0][:, -1]

    def forward(self, x: torch.Tensor, cal: torch.Tensor) -> torch.Tensor:
        o = self.head(torch.cat([self.rep(x), cal], 1))
        mid = o[:, 1]
        return torch.stack([mid - TF.softplus(o[:, 0]), mid, mid + TF.softplus(o[:, 2])], 1)


def _pinball(pred: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    q = torch.tensor(QUANTILES)
    e = y[:, None] - pred
    return torch.maximum(q * e, (q - 1) * e).mean()


def _future_loss(net: Net, x: torch.Tensor, fut: torch.Tensor) -> torch.Tensor:
    """MSE on the next AHEAD steps' values, only where a real observation fell in the step."""
    p = net.pre(net.rep(x)).view(-1, len(VAL_IDX), AHEAD)
    target, seen = fut[:, VAL_IDX], fut[:, OBS_OF_VAL]
    return ((p - target) ** 2 * seen).sum() / seen.sum().clamp(min=1)


def pretrain(x: np.ndarray, fut: np.ndarray, seed: int, epochs: int = 10) -> dict:
    """Trunk weights after self-supervised next-20-days forecasting."""
    torch.manual_seed(seed)
    net = Net("tcnn", 0)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
    xt, ft = torch.from_numpy(x), torch.from_numpy(fut)
    g = torch.Generator().manual_seed(seed)
    net.train()
    for _ in range(epochs):
        for b in torch.randperm(len(xt), generator=g).split(256):
            opt.zero_grad()
            _future_loss(net, xt[b], ft[b]).backward()
            opt.step()
    return {k: v.clone() for k, v in net.trunk.state_dict().items()}


def _train_one(x, cal, y, es, kind, seed, trunk, max_epochs=200, patience=20) -> Net:
    torch.manual_seed(seed)
    net = Net(kind, cal.shape[1])
    if trunk is not None:
        net.trunk.load_state_dict(trunk)
    opt = torch.optim.AdamW(net.parameters(), lr=5e-4 if trunk else 1e-3, weight_decay=1e-4)
    xt, ct, yt = (torch.from_numpy(a) for a in (x, cal, (y / Y_SCALE).astype(np.float32)))
    tr, va = np.flatnonzero(~es), torch.from_numpy(np.flatnonzero(es))
    g = torch.Generator().manual_seed(seed)
    best, best_state, wait = np.inf, None, 0
    for _ in range(max_epochs):
        net.train()
        for b in torch.from_numpy(tr)[torch.randperm(len(tr), generator=g)].split(64):
            opt.zero_grad()
            _pinball(net(xt[b], ct[b]), yt[b]).backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            loss = float(_pinball(net(xt[va], ct[va]), yt[va]))
        if loss < best - 1e-5:
            best, wait = loss, 0
            best_state = {k: v.clone() for k, v in net.state_dict().items()}
        elif (wait := wait + 1) >= patience:
            break
    net.load_state_dict(best_state)
    return net.eval()


def fit(rows: pd.DataFrame, x, cal, kind: str, trunks=None) -> list[Net]:
    """`SEEDS` networks on `rows` (needs unique_id, group, season, lead); `trunks` per seed."""
    es = (splits.assign_folds(rows, n=5, seed=splits.SEED + 2) == 0).to_numpy()
    return [
        _train_one(x, cal, rows.lead.to_numpy(float), es, kind, s, trunks[i] if trunks else None)
        for i, s in enumerate(SEEDS)
    ]


def predict(nets: list[Net], x, cal) -> np.ndarray:
    """(n, 3) lo/median/hi in days, averaged over the seed ensemble."""
    with torch.no_grad():
        q = np.mean([n(torch.from_numpy(x), torch.from_numpy(cal)).numpy() for n in nets], axis=0)
    return q * Y_SCALE
