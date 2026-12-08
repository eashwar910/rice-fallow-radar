"""Figures for the interim report, drawn from runs/*.csv and data/processed/*.parquet.

Run from the repo root, in two steps (the figure env has no geopandas, the project env no
matplotlib):
  1. In the project env, write data/interim/field_centroids.parquet (field_id, x, y) from the
     representative points of data/processed/fields.parquet.
  2. python3.11 reports/figures/make_figures.py   # any Python with matplotlib, pandas, pyarrow
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = Path(__file__).resolve().parent
plt.rcParams.update(
    {
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
    }
)
C = {
    "cal": "#4c72b0",
    "sens": "#dd8452",
    "few": "#55a868",
    "base": "#8c8c8c",
    "bad": "#c44e52",
    "pseudo": "#8172b3",
    "shift": "#937860",
}
HORIZONS = ["7 d", "14 d", "21 d"]


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.4)
    ax.axis("off")

    def box(x, y, w, h, text, built=True, color="#dbe7f3"):
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0.04",
                fc=color if built else "white",
                ec="#333",
                ls="-" if built else "--",
                lw=1,
            )
        )
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=7.5)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="->", lw=0.9, color="#333"))

    inputs = [
        "Sentinel-1 radar\n(VV, VH)",
        "Sentinel-2 optical\n(NDVI, NDWI)",
        "Weather\n(CHIRPS, ERA5-Land)",
        "Field polygons\n(FTW, ≥ 0.1 ha)",
    ]
    for i, t in enumerate(inputs):
        box(0.0, 3.4 - i * 0.95, 1.7, 0.7, t)
    box(
        2.2, 1.6, 1.7, 1.3, "Per-field series\n+ availability lags\n(Earth Engine\ncomputeFeatures)"
    )
    box(4.4, 1.6, 1.6, 1.3, "build_features\n(field_ids, as_of)\n5 leakage tests\nin CI")
    for i in range(4):
        arrow(1.75, 3.75 - i * 0.95, 2.2, 2.25)
    arrow(3.95, 2.25, 4.4, 2.25)
    box(6.5, 3.2, 1.5, 0.8, "M1 harvest\nforecaster + CQR", color="#d5ecd4")
    box(6.5, 2.0, 1.5, 0.8, "M2 transfer\nTN → Odisha + XAI", color="#d5ecd4")
    box(6.5, 0.8, 1.5, 0.8, "M3 sowing window", built=False)
    box(6.5, -0.3, 1.5, 0.8, "M4 PU ranking", built=False)
    box(8.5, 1.6, 1.4, 1.3, "Weekly alerts,\ndashboard,\n2026–27 replay", built=False)
    for y in (3.6, 2.4, 1.2, 0.1):
        arrow(6.05, 2.25, 6.5, y)
        arrow(8.05, y, 8.5, 2.25)
    ax.set_ylim(-0.4, 4.4)
    ax.text(
        0,
        -0.35,
        "Solid = built and evaluated (Nov 2026).  Dashed = planned (Dec 2026 – Mar 2027).",
        fontsize=7.5,
        style="italic",
    )
    fig.savefig(OUT / "fig3_pipeline.png")
    plt.close(fig)


def fig_calendar():
    s = pd.read_parquet(ROOT / "data/processed/sickle_m1_features.parquet")
    s = s.drop_duplicates("unique_id")
    s = s[s["season"] == "sep-feb"]
    lab = pd.read_parquet(ROOT / "data/processed/odisha_labels.parquet")
    lab = lab[lab["status"] == "ok"]

    # day counted from 1 Oct so Nov–Mar sits on one axis
    def day(d):
        d = pd.to_datetime(d)
        return (d - pd.to_datetime((d.dt.year - (d.dt.month < 10)).astype(str) + "-10-01")).dt.days

    fig, ax = plt.subplots(figsize=(7, 2.8))
    bins = np.arange(0, 181, 7)
    ax.hist(
        day(s["harvest"]),
        bins=bins,
        alpha=0.7,
        color=C["cal"],
        label=f"Tamil Nadu (SICKLE, Sep–Feb season, n={len(s)})",
    )
    for dist, col in (("baleswar", C["few"]), ("bolangir", C["sens"])):
        sub = lab[lab["district"] == dist]
        ax.hist(
            day(sub["midpoint"]),
            bins=bins,
            alpha=0.6,
            color=col,
            label=f"Odisha, {dist.title()} (hand labels 2025–26, n={len(sub)})",
        )
    ticks = pd.to_datetime(
        ["2025-10-01", "2025-11-01", "2025-12-01", "2026-01-01", "2026-02-01", "2026-03-01"]
    )
    ax.set_xticks((ticks - ticks[0]).days, ["1 Oct", "1 Nov", "1 Dec", "1 Jan", "1 Feb", "1 Mar"])
    ax.set_ylabel("Fields per week")
    ax.set_xlabel("Harvest date")
    ax.legend(frameon=False, fontsize=7.5)
    fig.savefig(OUT / "fig2_harvest_calendars.png")
    plt.close(fig)


def fig_m1():
    d = pd.read_csv(RUNS / "sickle_m1_lightgbm.csv")
    arms = [
        ("seasonal_mean", "Seasonal mean", C["base"]),
        ("all", "All 56 features", C["sens"]),
        ("all+pool", "All 56 + pooling", "#f0b27a"),
        ("calendar-4", "Calendar-4", C["cal"]),
        ("calendar-4+pool", "Calendar-4 + pooling (M1)", "#1f3b73"),
    ]
    subs = ["lead 7d (4-10)", "lead 14d (11-17)", "lead 21d (18-24)"]
    fig, ax = plt.subplots(figsize=(7, 2.9))
    w = 0.16
    for i, (key, lab, col) in enumerate(arms):
        r = d[(d.model == key) & d.subset.isin(subs)].set_index("subset").loc[subs]
        x = np.arange(3) + (i - 2) * w
        ax.bar(
            x,
            r.mae,
            w,
            color=col,
            label=lab,
            yerr=[r.mae - r.lo, r.hi - r.mae],
            error_kw=dict(lw=0.7, capsize=2),
        )
    ax.axhline(7, ls=":", color="k", lw=0.8)
    ax.text(2.45, 7.2, "proposal target ≤ 7 d", fontsize=7)
    ax.set_xticks(range(3), HORIZONS)
    ax.set_xlabel("Forecast horizon")
    ax.set_ylabel("MAE (days), 95% CI")
    ax.legend(frameon=False, fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.2))
    fig.savefig(OUT / "fig4_m1_horizons.png")
    plt.close(fig)


M2_ARMS = [
    ("zero-shot M1", "Zero-shot M1 (calendar)", C["bad"], "o-"),
    ("Odisha-calendar", "Odisha calendar (CSISA)", C["base"], "s--"),
    ("shift base+s1+s2", "Shifted clock", C["shift"], "v-"),
    ("zs s1+s2", "Zero-shot S1+S2 (no clock)", C["sens"], "^-"),
    ("pseudo base+s1+s2", "Pseudo-labels", C["pseudo"], "D-"),
    ("few s1+s2", "Few-shot S1+S2 (headline)", C["few"], "o-"),
]


def fig_m2_horizons(arms, out):
    d = pd.read_csv(RUNS / "odisha_m2_final.csv")
    subs = ["lead 7d", "lead 14d", "lead 21d"]
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    for i, (key, lab, col, st) in enumerate(arms):
        r = d[(d.arm == key) & d.subset.isin(subs)].set_index("subset").loc[subs]
        off = (i - (len(arms) - 1) / 2) * 0.04  # dodge so the CIs don't overlap
        ax.errorbar(
            np.arange(3) + off,
            r.mae,
            yerr=[r.mae - r.mae_lo, r.mae_hi - r.mae],
            fmt=st,
            color=col,
            label=lab,
            lw=1.4,
            ms=4,
            elinewidth=0.7,
            capsize=2,
        )
    ref = d[(d.arm == "few s1+s2") & d.subset.isin(subs)].set_index("subset").loc[subs]
    ax.plot(
        range(3), ref.sickle_mid, ":", color="k", lw=1, label="Same model on Tamil Nadu (reference)"
    )
    ax.set_xticks(range(3), HORIZONS)
    ax.set_xlabel("Forecast horizon")
    ax.set_ylabel("Midpoint MAE (days), 95% CI")
    ax.set_ylim(0, 23)
    ax.legend(frameon=False, fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    fig.savefig(OUT / out)
    plt.close(fig)


def fig_m2_v2():
    """Report Figure 7 plus the two in-region arms (post-hoc view, D-037; arms pre-registered)."""
    fig_m2_horizons(
        M2_ARMS
        + [
            ("in-region s1+s2", "In-region S1+S2", "#64b5cd", "P-"),
            ("in-region base+s1+s2", "In-region base+S1+S2", "#da8bc3", "X-"),
        ],
        "fig7_v2.png",
    )


def fig_m2():
    fig_m2_horizons(M2_ARMS, "fig5_m2_horizons.png")
    d = pd.read_csv(RUNS / "odisha_m2_final.csv")

    arms_cov = [
        ("zero-shot M1", "Zero-shot M1"),
        ("zs s1+s2", "Zero-shot S1+S2"),
        ("shift base+s1+s2", "Shifted clock"),
        ("pseudo base+s1+s2", "Pseudo-labels"),
    ]
    fig, ax = plt.subplots(figsize=(6, 2.8))
    x = np.arange(len(arms_cov))
    a7 = d[d.subset == "all leads"].set_index("arm")
    before = [a7.loc[f"{k} [before]", "coverage"] for k, _ in arms_cov]
    after = [a7.loc[k, "coverage"] for k, _ in arms_cov]
    ax.bar(x - 0.18, before, 0.36, color=C["bad"], label="Tamil Nadu calibration only")
    ax.bar(x + 0.18, after, 0.36, color=C["few"], label="After Odisha recalibration")
    few = [a7.loc[k, "coverage"] for k in ("few s1+s2", "few base+s1+s2")]
    ax.bar([len(x) + 0.18, len(x) + 1.18], few, 0.36, color=C["few"])
    ax.set_xticks(
        list(x) + [len(x), len(x) + 1],
        [lab for _, lab in arms_cov] + ["Few-shot S1+S2", "Few-shot base+S1+S2"],
        rotation=20,
        ha="right",
        fontsize=7.5,
    )
    ax.axhspan(85, 95, color="#eee", zorder=0)
    ax.axhline(90, color="k", lw=0.8, ls=":")
    ax.set_ylim(60, 100)
    ax.set_ylabel("Coverage of 90% interval (%)")
    ax.legend(frameon=False, fontsize=7, loc="lower right")
    fig.savefig(OUT / "fig6_m2_coverage.png")
    plt.close(fig)


def fig_xai():
    s = pd.read_csv(RUNS / "odisha_m2_xai_shap.csv")
    s = s[(s.arm == "base+s1+s2") & (s.bucket != "all")]
    dl = pd.read_csv(RUNS / "odisha_m2_xai_deletion.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 2.8))
    for dom, col in (("SICKLE", C["cal"]), ("Odisha", C["bad"])):
        r = s[s.domain == dom]
        a.plot(
            range(3), r.clock_shap, "o-", color=col, label="Tamil Nadu" if dom == "SICKLE" else dom
        )
        q = dl[dl.domain == dom]
        b.plot(
            q.k,
            q.shap_order,
            "-",
            color=col,
            label=f"{'Tamil Nadu' if dom == 'SICKLE' else dom}, SHAP order",
        )
        b.plot(
            q.k,
            q.random_order,
            "--",
            color=col,
            label=f"{'Tamil Nadu' if dom == 'SICKLE' else dom}, random order",
        )
    a.axhline(0, color="k", lw=0.6)
    a.set_xticks(range(3), HORIZONS)
    a.set_ylabel("Signed SHAP of season clock (days)")
    a.set_title("(a) Where the bias sits", fontsize=8.5)
    a.legend(frameon=False, fontsize=7)
    b.set_xlabel("Features deleted (k)")
    b.set_ylabel("Mean |change in forecast| (days)")
    b.set_title("(b) Deletion test (faithfulness)", fontsize=8.5)
    b.legend(frameon=False, fontsize=6.5)
    fig.tight_layout()
    fig.savefig(OUT / "fig7_xai.png")
    plt.close(fig)


def fig_gantt():
    tasks = [
        ("Interim report", "2026-11-28", "2026-12-03", "done"),
        ("Temporal CNN + LSTM for M1", "2026-12-04", "2026-12-10", "o1"),
        ("SICKLE locked-test unlock", "2026-12-11", "2026-12-12", "o1"),
        ("Integrated gradients, radar-only check, re-tick", "2026-12-12", "2026-12-31", "o1"),
        ("2026–27 ingestion for replay", "2026-12-15", "2027-01-31", "o3"),
        ("Optional Jan labelling (D-018 C)", "2027-01-05", "2027-01-25", "o3"),
        ("M3 sowing window", "2027-01-05", "2027-02-20", "o2"),
        ("M4 PU ranking", "2027-01-15", "2027-02-28", "o2"),
        ("Integration, dashboard, replay", "2027-02-10", "2027-03-05", "o3"),
        ("Dissertation writing", "2027-03-05", "2027-04-07", "w"),
        ("Buffer", "2027-04-08", "2027-04-14", "w"),
    ]
    col = {"done": C["base"], "o1": C["cal"], "o2": C["few"], "o3": C["sens"], "w": C["pseudo"]}
    fig, ax = plt.subplots(figsize=(8, 3.2))
    for i, (_, s0, s1, k) in enumerate(tasks):
        s0, s1 = pd.Timestamp(s0), pd.Timestamp(s1)
        ax.barh(i, (s1 - s0).days + 1, left=matplotlib.dates.date2num(s0), color=col[k], height=0.6)
    ax.set_yticks(range(len(tasks)), [t[0] for t in tasks], fontsize=7.5)
    ax.invert_yaxis()
    ax.xaxis_date()
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    for m, lab in (
        ("2026-12-11", "M1 held-out"),
        ("2027-03-05", "Model freeze"),
        ("2027-04-15", "Submit"),
    ):
        x = matplotlib.dates.date2num(pd.Timestamp(m))
        ax.axvline(x, color="k", lw=0.7, ls=":")
        ax.text(x, -0.9, lab, fontsize=7, ha="center")
    from matplotlib.patches import Patch

    ax.legend(
        handles=[
            Patch(color=col[k], label=name)
            for k, name in (
                ("o1", "O1 forecast + transfer"),
                ("o2", "O2 window + ranking"),
                ("o3", "O3 system + replay"),
                ("w", "Writing"),
            )
        ],
        frameon=False,
        fontsize=7,
        loc="lower left",
    )
    fig.savefig(OUT / "fig8_gantt.png")
    plt.close(fig)


def fig_map():
    # centroids cached by the project env (geopandas is not in the figure env)
    f = pd.read_parquet(ROOT / "data/interim/field_centroids.parquet")
    lab = pd.read_parquet(ROOT / "data/processed/odisha_labels.parquet")
    lab = lab[lab.status == "ok"]
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.6))
    for ax, dist, pre in ((axes[0], "Bolangir", "bol"), (axes[1], "Baleswar", "bal")):
        m = f["field_id"].str.startswith(pre)
        ax.scatter(f.x[m], f.y[m], s=0.02, color="#9bbf85", rasterized=True)
        sub = lab[lab.district == dist.lower()]
        ax.scatter(
            sub.lon,
            sub.lat,
            s=9,
            facecolor=np.where(sub.eval_lock, C["bad"], "white"),
            edgecolor="k",
            lw=0.5,
        )
        ax.set_title(f"{dist} ({m.sum():,} fields)", fontsize=8.5)
        ax.set_aspect("equal")
        ax.tick_params(labelsize=7)
        ax.set_xlabel("Longitude (°E)", fontsize=7.5)
    axes[0].set_ylabel("Latitude (°N)", fontsize=7.5)
    axes[0].scatter(
        [], [], s=9, color=C["bad"], edgecolor="k", lw=0.5, label="Locked test field (92)"
    )
    axes[0].scatter(
        [], [], s=9, color="white", edgecolor="k", lw=0.5, label="Development field (61)"
    )
    axes[0].legend(frameon=False, fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(OUT / "fig1_study_area.png")
    plt.close(fig)


def fig_ablation():
    d = pd.read_csv(RUNS / "sickle_m1_lightgbm.csv")
    d = d[d.subset == "all leads"].set_index("model")
    arms = [
        ("calendar-4", "Calendar-4"),
        ("base-5", "Base-5 (calendar + area)"),
        ("base+s1", "Base + S1"),
        ("base+s1+weather", "Base + S1 + weather"),
        ("base+s2+weather", "Base + S2 + weather"),
        ("all", "All features"),
        ("sensors only", "Sensors only (no calendar)"),
        ("s1 only", "S1 only (no calendar)"),
    ]
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    for i, (key, _) in enumerate(arms):
        for dy, suf, col, name in (
            (-0.17, "", C["sens"], "No pooling"),
            (0.17, "+pool", C["cal"], "With pooling"),
        ):
            r = d.loc[key + suf]
            ax.errorbar(
                r.mae,
                i + dy,
                xerr=[[r.mae - r.lo], [r.hi - r.mae]],
                fmt="o",
                color=col,
                ms=4,
                elinewidth=0.9,
                capsize=2,
                label=name if i == 0 else None,
            )
    for j, (key, _) in enumerate(
        (("seasonal_mean", "Seasonal mean"), ("vh_peak_rule", "VH-peak rule"))
    ):
        r = d.loc[key]
        ax.errorbar(
            r.mae,
            len(arms) + j,
            xerr=[[r.mae - r.lo], [r.hi - r.mae]],
            fmt="s",
            color=C["base"],
            ms=4,
            elinewidth=0.9,
            capsize=2,
            label="Baseline" if j == 0 else None,
        )
    labels = [lab for _, lab in arms] + ["Seasonal mean", "VH-peak rule"]
    ax.set_yticks(range(len(labels)), labels, fontsize=7.5)
    ax.invert_yaxis()
    ax.axvline(7, ls=":", color="k", lw=0.8)
    ax.set_xlabel("MAE (days), all leads, 95% group-bootstrap CI")
    ax.legend(frameon=False, fontsize=7, loc="upper right")
    fig.savefig(OUT / "fig_m1_ablation.png")
    plt.close(fig)


def fig_m1_calibration():
    d = pd.read_csv(RUNS / "sickle_m1_conformal.csv")
    subs = ["lead 7d (4-10)", "lead 14d (11-17)", "lead 21d (18-24)", "all leads"]
    vs = [
        ("raw + marginal", "Unpooled, single offset", C["sens"]),
        ("pooled + marginal", "Pooled, single offset", C["base"]),
        ("pooled + by n_acc", "Pooled, offset per stratum (M1)", C["cal"]),
    ]
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 2.8))
    w = 0.26
    for i, (key, lab, col) in enumerate(vs):
        r = d[d.variant == key].set_index("subset").loc[subs]
        x = np.arange(4) + (i - 1) * w
        a.bar(
            x,
            r.coverage,
            w,
            color=col,
            label=lab,
            yerr=[r.coverage - r.cov_lo, r.cov_hi - r.coverage],
            error_kw=dict(lw=0.7, capsize=2),
        )
        b.bar(x, r.mean_width, w, color=col)
    ticks = HORIZONS + ["All"]
    a.axhspan(85, 95, color="#eee", zorder=0)
    a.axhline(90, color="k", lw=0.8, ls=":")
    a.set_ylim(60, 100)
    a.set_xticks(range(4), ticks)
    a.set_ylabel("Coverage of 90% interval (%)")
    a.set_title("(a) Coverage", fontsize=8.5)
    fig.legend(
        *a.get_legend_handles_labels(),
        frameon=False,
        fontsize=7,
        ncol=3,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.08),
    )
    b.set_xticks(range(4), ticks)
    b.set_ylabel("Mean interval width (days)")
    b.set_title("(b) Width (narrower is better)", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(OUT / "fig_m1_calibration.png")
    plt.close(fig)


def fig_pred_obs():
    m1 = pd.read_parquet(RUNS / "sickle_m1_lightgbm_rows.parquet")
    m2 = pd.read_parquet(RUNS / "odisha_m2_final_rows.parquet")
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 3.2), sharey=True)
    a.scatter(m1.lead, m1["calendar-4+pool"], s=4, alpha=0.3, color=C["cal"], lw=0)
    a.set_title(f"(a) M1 on Tamil Nadu (n={len(m1)})", fontsize=8.5)
    a.set_ylabel("Forecast days to harvest")
    for key, lab, col in (
        ("zero-shot M1", "Zero-shot M1", C["bad"]),
        ("few s1+s2", "Few-shot S1+S2", C["few"]),
    ):
        b.scatter(m2.lead, m2[f"{key} pred"], s=4, alpha=0.35, color=col, lw=0, label=lab)
    b.set_title(f"(b) M2 on Odisha, locked 60% (n={len(m2)})", fontsize=8.5)
    b.legend(frameon=False, fontsize=7, markerscale=3, loc="upper left")
    lim = (0, 60)
    for ax, xl in (
        (a, "Observed days to harvest"),
        (b, "Observed days to harvest (label midpoint)"),
    ):
        ax.plot(lim, lim, color="k", lw=0.8, ls=":")
        ax.set_xlim(lim)
        ax.set_ylim(-15, 75)
        ax.set_xlabel(xl)
    fig.tight_layout()
    fig.savefig(OUT / "fig_pred_obs.png")
    plt.close(fig)


if __name__ == "__main__":
    for fn in (
        fig_pipeline,
        fig_calendar,
        fig_ablation,
        fig_m1,
        fig_m1_calibration,
        fig_m2,
        fig_m2_v2,
        fig_pred_obs,
        fig_xai,
        fig_gantt,
        fig_map,
    ):
        fn()
        print("ok", fn.__name__)
