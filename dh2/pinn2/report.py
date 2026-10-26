"""Summary tables, verdict table and figures of work package B2 from the run tables.  python3 dh2/pinn2/report.py
Reads tables/probes.csv, m1_runs.csv, m2_runs.csv and tables/train_m1_*.csv; writes summary / verdict CSVs and 300 dpi figures to results/pinn2/."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "pinn2"
TAB = RES / "tables"
FIG = RES / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 15, "axes.titlesize": 17, "axes.labelsize": 16, "legend.fontsize": 13, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "axes.spines.top": False, "axes.spines.right": False})
COL = {"old_ann": "#9aa0a6", "ann": "#1f77b4", "dann": "#2a9d8f", "old_pinn": "#e9a03b", "pinn_old": "#e9a03b", "pinn_new": "#c0392b"}
LAB = {"old_ann": "ANN (results/pinn)", "ann": "ANN (tuned)", "dann": "Differential ANN", "old_pinn": "PINN (old)", "pinn_old": "PINN (old)", "pinn_new": "PINN (new, best)"}
M1_METRICS = ["dev_mean", "real_mean", "real_p95", "real_max", "gamma_med", "gamma_p95", "res_median", "res_p95", "res_rms",
              "arb_convex", "arb_monotone", "arb_calendar", "arb_worst_convex", "wall_s"]


def agg(df, by, cols):
    g = df.groupby(by)[cols]
    m = g.mean(); s = g.std(ddof=1); n = g.size()
    out = m.add_suffix("_mean").join(s.add_suffix("_sd")); out["n_seeds"] = n
    return out.reset_index()


def verdict(a_mean, a_sd, b_mean, b_sd):
    """b (a PINN) against a (the best ANN): lower is better."""
    gap = a_mean - b_mean; spread = max(a_sd, b_sd)
    if gap > 0 and gap > spread:
        return "PINN beats"
    if gap < 0 and -gap > spread:
        return "PINN loses"
    return "tie (within seed spread)"


def m1_tables():
    df = pd.read_csv(TAB / "m1_runs.csv")
    s = agg(df, "method", M1_METRICS)
    s.to_csv(TAB / "m1_summary.csv", index=False)
    ms = s.set_index("method")
    best_ann = min([m for m in ("ann", "dann") if m in ms.index], key=lambda m: ms.loc[m, "dev_mean_mean"])
    rows = []
    for pm in [m for m in ("old_pinn", "pinn_new") if m in ms.index]:
        for met in M1_METRICS[:-1]:
            a, b = ms.loc[best_ann], ms.loc[pm]
            rows.append({"pinn": pm, "versus": best_ann, "metric": met, "ann_mean": a[met + "_mean"], "ann_sd": a[met + "_sd"], "pinn_mean": b[met + "_mean"],
                         "pinn_sd": b[met + "_sd"], "verdict": verdict(a[met + "_mean"], a[met + "_sd"], b[met + "_mean"], b[met + "_sd"])})
    v = pd.DataFrame(rows); v.to_csv(TAB / "m1_verdict.csv", index=False)
    return df, s, v, best_ann


def m2_tables():
    df = pd.read_csv(TAB / "m2_runs.csv")
    s = agg(df, ["method", "size"], ["dev_mean", "real_mean", "real_p95", "real_max", "wall_s"])
    s.to_csv(TAB / "m2_summary.csv", index=False)
    rows = []
    for n, g in s.groupby("size"):
        g = g.set_index("method")
        anns = [m for m in ("ann", "dann") if m in g.index]
        best = min(anns, key=lambda m: g.loc[m, "dev_mean_mean"])
        for pm in [m for m in ("pinn_old", "pinn_new") if m in g.index]:
            for met in ("real_mean", "real_p95"):
                a, b = g.loc[best], g.loc[pm]
                rows.append({"size": n, "pinn": pm, "best_ann": best, "metric": met, "ann_mean": a[met + "_mean"], "ann_sd": a[met + "_sd"], "pinn_mean": b[met + "_mean"],
                             "pinn_sd": b[met + "_sd"], "verdict": verdict(a[met + "_mean"], a[met + "_sd"], b[met + "_mean"], b[met + "_sd"])})
    v = pd.DataFrame(rows); v.to_csv(TAB / "m2_verdict.csv", index=False)
    return df, s, v


def fig_labels(m2, m1s):
    FIG.mkdir(parents=True, exist_ok=True)
    fig, axs = plt.subplots(1, 2, figsize=(15, 6.2))
    for ax, met, ttl in zip(axs, ("real_mean", "real_p95"), ("Mean IV error", "95th-percentile IV error")):
        for m in ("ann", "dann", "pinn_old", "pinn_new"):
            d = m2[m2.method == m].sort_values("size")
            if d.empty:
                continue
            ax.errorbar(d["size"], d[met + "_mean"], yerr=d[met + "_sd"], color=COL[m], marker="o", lw=2.5, ms=8, capsize=5, label=LAB[m])
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlabel("labelled rows (parameter set x strike)"); ax.set_ylabel(ttl + ", real held-out chains (vol pts)")
        ax.set_title(ttl + f" vs labels, equal steps")
        ax.grid(alpha=0.3, which="both")
    axs[0].legend(loc="upper right")
    fig.suptitle("Scarce-label regime (mean +- sd over 3 seeds, 5,000 steps for every method)", fontsize=17)
    fig.tight_layout()
    fig.savefig(FIG / "error_vs_labels.png", dpi=300); plt.close(fig)


def fig_bars(m1s):
    ms = m1s.set_index("method")
    order = [m for m in ("old_ann", "ann", "dann", "old_pinn", "pinn_new") if m in ms.index]
    panels = [("real_mean", "Mean IV error (vol pts)\nreal held-out chains"), ("gamma_med", "Median gamma error\n(fraction of Black gamma)"),
              ("res_median", "Median PDE residual\n(vol pts)"), ("arb_convex", "Butterfly violations\n(share of triples, tol 1e-6)"),
              ("arb_monotone", "Strike-monotonicity violations\n(share)"), ("arb_calendar", "Calendar violations\n(share)")]
    fig, axs = plt.subplots(2, 3, figsize=(18, 10.5))
    for ax, (met, ttl) in zip(axs.ravel(), panels):
        v = [ms.loc[m, met + "_mean"] for m in order]; e = [ms.loc[m, met + "_sd"] for m in order]
        ax.bar(range(len(order)), v, yerr=e, color=[COL[m] for m in order], capsize=6)
        ax.set_xticks(range(len(order))); ax.set_xticklabels([LAB[m].replace(" (", "\n(") for m in order], rotation=0, fontsize=11)
        ax.set_title(ttl); ax.grid(alpha=0.3, axis="y")
    fig.suptitle("Full-label regime, 30,000 steps (mean +- sd over 3 seeds; lower is better)", fontsize=18)
    fig.tight_layout()
    fig.savefig(FIG / "greeks_arbitrage_bars.png", dpi=300); plt.close(fig)


def fig_curves():
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    for m in ("ann", "dann", "pinn_old", "pinn_new"):
        cs = []
        for s in range(3):
            f = TAB / f"train_m1_{m}_s{s}.csv"
            if f.exists():
                cs.append(pd.read_csv(f).set_index("step")["val_iv_mean"])
        if cs:
            c = pd.concat(cs, axis=1)
            ax.plot(c.index, c.mean(1), color=COL[m], lw=2.5, marker="o", label=LAB[m])
            ax.fill_between(c.index, c.min(1), c.max(1), color=COL[m], alpha=0.2)
    ax.set_yscale("log"); ax.set_xlabel("optimiser step"); ax.set_ylabel("development-set mean IV error (vol pts)")
    ax.set_title("Training curves (development set, band = min-max over 3 seeds)"); ax.grid(alpha=0.3, which="both"); ax.legend()
    fig.tight_layout(); fig.savefig(FIG / "training_curves.png", dpi=300); plt.close(fig)


def fig_probes():
    p = pd.read_csv(TAB / "probes.csv").sort_values("dev_mean", ascending=False)
    fig, ax = plt.subplots(figsize=(11, 0.42 * len(p) + 2))
    col = ["#1f77b4" if n.startswith("A_") else "#2a9d8f" if n.startswith("D_") else "#c0392b" for n in p["name"]]
    ax.barh(p["name"], p["dev_mean"], color=col)
    ax.set_xlabel("development-set mean IV error (vol pts), 6,000-step probes, seed 0"); ax.set_title("Development probes (blue ANN, green differential ANN, red PINN variants)")
    ax.tick_params(axis="y", labelsize=12); ax.grid(alpha=0.3, axis="x")
    fig.tight_layout(); fig.savefig(FIG / "probes.png", dpi=300); plt.close(fig)


if __name__ == "__main__":
    what = sys.argv[1:] or ["probes", "m1", "m2"]
    if "probes" in what and (TAB / "probes.csv").exists():
        fig_probes()
    if "m1" in what and (TAB / "m1_runs.csv").exists():
        df, s, v, best = m1_tables(); fig_bars(s); fig_curves(); print("best ANN (dev):", best); print(v.to_string())
    if "m2" in what and (TAB / "m2_runs.csv").exists():
        d2, s2, v2 = m2_tables()
        if (TAB / "m1_summary.csv").exists():
            pass
        fig_labels(s2, None); print(v2.to_string())
