"""Round-3 finals (Amendment 2): tables, verdicts and figures for the *_r3 methods, written NEXT TO (never over) the first-finals report.
    python3 dh2/pinn2/report_r3.py
Methods: ann_r3, dann_r3, pinn_old_r3, pinn_new_r3, hybrid_r3 (hybrid = differential ANN + PDE term, EXPLORATORY until it passes the same win rule).
Win rule (PROTOCOL.md): a challenger beats an opponent on a metric if its 3-seed mean is lower AND the gap exceeds the larger seed SD (ddof=1); ties inside the spread.
Challengers are compared with BOTH the strongest ANN (lower mean development error of ann_r3 / dann_r3) and the plain tuned ANN (ann_r3)."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn2.report import M1_METRICS, TAB, agg  # noqa: E402

import os  # noqa: E402

# R3_SEEDS (default "0,1,2") picks which seeds are scored and R3_TAG (default "r3") names the output files, so the 3-seed verdict is never overwritten:
#   R3_SEEDS=0,1,2,3,4,5,6,7 R3_TAG=r3_8seed python3 dh2/pinn2/report_r3.py
SEEDS = [int(x) for x in os.environ.get("R3_SEEDS", "0,1,2").split(",")]
TAG = os.environ.get("R3_TAG", "r3")
FIG = ROOT / "results" / "pinn2" / f"figures_{TAG}"
FIG.mkdir(parents=True, exist_ok=True)
M = ["ann_r3", "dann_r3", "pinn_old_r3", "pinn_new_r3", "hybrid_r3"]
LAB = {"ann_r3": "ANN (tuned)", "dann_r3": "Differential ANN", "pinn_old_r3": "PINN (old recipe)", "pinn_new_r3": "PINN (new)", "hybrid_r3": "Hybrid (dANN + PDE)"}
COL = {"ann_r3": "#1f77b4", "dann_r3": "#2a9d8f", "pinn_old_r3": "#e9a03b", "pinn_new_r3": "#c0392b", "hybrid_r3": "#6a3d9a"}
plt.rcParams.update({"font.size": 14, "axes.titlesize": 16, "axes.labelsize": 15, "legend.fontsize": 12, "axes.spines.top": False, "axes.spines.right": False})


def verdict(opp_mean, opp_sd, ch_mean, ch_sd):
    gap = opp_mean - ch_mean
    spread = max(opp_sd, ch_sd)
    if gap > 0 and gap > spread:
        return "beats"
    if gap < 0 and -gap > spread:
        return "loses"
    return "tie"


df = pd.read_csv(TAB / "m1_runs.csv")
df = df[df.method.isin(M) & df.seed.isin(SEEDS)]
s = agg(df, "method", M1_METRICS)
s.to_csv(TAB / f"m1_summary_{TAG}.csv", index=False)
ms = s.set_index("method")
best_ann = min(["ann_r3", "dann_r3"], key=lambda m: ms.loc[m, "dev_mean_mean"])
rows = []
for ch in ("pinn_old_r3", "pinn_new_r3", "hybrid_r3", "dann_r3"):
    for opp in sorted({best_ann, "ann_r3"} - {ch}):
        for met in M1_METRICS[:-1]:
            o, c = ms.loc[opp], ms.loc[ch]
            rows.append({"challenger": ch, "opponent": opp, "metric": met, "opp_mean": o[met + "_mean"], "opp_sd": o[met + "_sd"], "ch_mean": c[met + "_mean"],
                         "ch_sd": c[met + "_sd"], "verdict": verdict(o[met + "_mean"], o[met + "_sd"], c[met + "_mean"], c[met + "_sd"])})
v1 = pd.DataFrame(rows)
v1.to_csv(TAB / f"m1_verdict_{TAG}.csv", index=False)

d2 = pd.read_csv(TAB / "m2_runs.csv")
d2 = d2[d2.method.isin(M) & d2.seed.isin(SEEDS)]
s2 = agg(d2, ["method", "size"], ["dev_mean", "real_mean", "real_p95", "real_max", "wall_s"])
s2.to_csv(TAB / f"m2_summary_{TAG}.csv", index=False)
rows = []
for n, g in s2.groupby("size"):
    g = g.set_index("method")
    best2 = min(["ann_r3", "dann_r3"], key=lambda m: g.loc[m, "dev_mean_mean"])
    for ch in ("pinn_old_r3", "pinn_new_r3", "hybrid_r3", "dann_r3"):
        for opp in sorted({best2, "ann_r3"} - {ch}):
            for met in ("real_mean", "real_p95"):
                o, c = g.loc[opp], g.loc[ch]
                rows.append({"size": n, "challenger": ch, "opponent": opp, "metric": met, "opp_mean": o[met + "_mean"], "opp_sd": o[met + "_sd"], "ch_mean": c[met + "_mean"],
                             "ch_sd": c[met + "_sd"], "verdict": verdict(o[met + "_mean"], o[met + "_sd"], c[met + "_mean"], c[met + "_sd"])})
v2 = pd.DataFrame(rows)
v2.to_csv(TAB / f"m2_verdict_{TAG}.csv", index=False)

# figures
panels = [("real_mean", "Mean IV error (vol pts)"), ("real_p95", "95th-percentile IV error"), ("gamma_med", "Median gamma error"),
          ("res_rms", "PDE residual (RMS, vol pts)"), ("arb_convex", "Butterfly violations (share)"), ("arb_calendar", "Calendar violations (share)")]
fig, axs = plt.subplots(2, 3, figsize=(18, 10))
for ax, (met, ttl) in zip(axs.ravel(), panels):
    ax.bar(range(len(M)), [ms.loc[m, met + "_mean"] for m in M], yerr=[ms.loc[m, met + "_sd"] for m in M], color=[COL[m] for m in M], capsize=5)
    ax.set_xticks(range(len(M)))
    ax.set_xticklabels([LAB[m].replace(" (", "\n(") for m in M], fontsize=9)
    ax.set_title(ttl)
    ax.grid(alpha=0.3, axis="y")
fig.suptitle("Round-3 finals, 30,000 steps, real held-out chains (mean +- sd, 3 seeds; lower is better)", fontsize=17)
fig.tight_layout()
fig.savefig(FIG / "bars_r3.png", dpi=250)
plt.close(fig)
fig, axs = plt.subplots(1, 2, figsize=(15, 6))
for ax, met, ttl in zip(axs, ("real_mean", "real_p95"), ("Mean IV error", "95th-percentile IV error")):
    for m in M:
        d = s2[s2.method == m].sort_values("size")
        ax.errorbar(d["size"], d[met + "_mean"], yerr=d[met + "_sd"], color=COL[m], marker="o", lw=2.2, capsize=4, label=LAB[m])
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("labelled rows")
    ax.set_ylabel(ttl + " (vol pts)")
    ax.grid(alpha=0.3, which="both")
axs[0].legend()
fig.suptitle("Scarce-label regime, 5,000 steps for every method (3 seeds)", fontsize=16)
fig.tight_layout()
fig.savefig(FIG / "labels_r3.png", dpi=250)
plt.close(fig)

pd.set_option("display.width", 220)
print("best ANN by development error:", best_ann)
print(ms[[c for c in ms.columns if c.endswith("_mean") and c.split("_mean")[0] in ("dev_mean", "real_mean", "real_p95", "gamma_med", "res_rms", "arb_convex")]].round(4).to_string())
print()
piv = v1.pivot_table(index=["challenger", "opponent"], columns="metric", values="verdict", aggfunc="first")
print(piv[["real_mean", "real_p95", "gamma_med", "gamma_p95", "res_rms", "res_p95", "arb_convex", "arb_monotone"]].to_string())
print()
print(v2[v2.metric == "real_mean"].pivot_table(index=["challenger", "opponent"], columns="size", values="verdict", aggfunc="first").to_string())
