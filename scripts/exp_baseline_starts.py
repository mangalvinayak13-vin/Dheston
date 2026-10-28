"""Work package F2, part 2: a fairer exact-calibration baseline (32 starts instead of 4) for the PINN-accelerated comparison.

    python3 scripts/exp_baseline_starts.py run [--shard i/n]    # exact diffusion-Double-Heston calibration with 32 starts on the 118 paired days (resumable)
    python3 scripts/exp_baseline_starts.py report               # tables, figures, headline.json from the cached per-day results

Same objective, bounds, thinning (14 quotes per expiry), soft-L1 loss, scaling and max_nfev (120) as dh2.calib.fit_day; seed = the day's index (as in
results/pinn_calib and results/attribution). Because the random starts are drawn one after another from the seeded generator, the first 4 of the 32 starts ARE the
4-start baseline's starts, so the 32-start result can never have a higher cost than the 4-start one, and the best-of-4/8/16/32 curve is read off one run.
The accelerated method is NOT rerun: its frozen results are read from results/pinn_calib/per_day.csv.  Single process per shard, BLAS 1 thread.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import pickle
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2 import calib, calib_pinn as CP, models as M   # noqa: E402
from dh2.data import load_all                          # noqa: E402

OUT = ROOT / "results" / "baseline_starts"
CACHE = OUT / "_cache"
SPLIT = date(2022, 1, 1)
NS = 32
PREFIX = (4, 8, 16, 32)
SAMPLE = ROOT / "results" / "svi" / "sample_days.csv"
PINN = ROOT / "results" / "pinn_calib" / "per_day.csv"


def world():
    S = load_all()
    tst = [i for i, s in enumerate(S) if s.day >= SPLIT][::10]
    sd = pd.read_csv(SAMPLE)["day"].tolist()
    assert [S[i].day.isoformat() for i in tst] == sd and len(tst) == 118
    return S, tst


def fit32(S, seed):
    t0, c0 = time.perf_counter(), time.process_time()
    rng = np.random.default_rng(seed)
    idx = M.thin(S, 14)
    lo, hi = (np.array(b) for b in calib.BOUNDS[CP.MODEL])
    runs = []
    for u0 in calib.starts(CP.MODEL, S, rng, NS):
        f = CP.Counter(lambda u: CP.exact_residual(u, S, idx))
        t1 = time.perf_counter()
        try:
            r = least_squares(f, u0, bounds=(lo, hi), loss="soft_l1", f_scale=CP.FS, x_scale=np.maximum(hi - lo, 1e-9) * 0.05, max_nfev=120)
            runs.append({"u": r.x.copy(), "cost": float(r.cost), "nfev": int(r.nfev), "calls": f.n, "sec": time.perf_counter() - t1})
        except Exception:
            runs.append({"u": None, "cost": np.inf, "nfev": 0, "calls": f.n, "sec": time.perf_counter() - t1})
    out = {"runs": runs, "sec_total": time.perf_counter() - t0, "cpu_total": time.process_time() - c0, "n": S.n, "load1": os.getloadavg()[0]}
    for k in PREFIX:
        b = min(range(k), key=lambda j: runs[j]["cost"])
        sc = CP.score(runs[b]["u"], S, idx)
        out[f"best{k}"] = {"start": b, "cost": runs[b]["cost"], "rmse": sc["rmse"], "u": runs[b]["u"],
                           "calls": int(sum(r["calls"] for r in runs[:k])), "sec": float(sum(r["sec"] for r in runs[:k]))}
    return out


def run(shard):
    i0, n = shard
    S, tst = world()
    CACHE.mkdir(parents=True, exist_ok=True)
    for pos, i in enumerate(tst):
        if pos % n != i0:
            continue
        p = CACHE / f"day_{i}.pkl"
        if p.exists():
            continue
        r = fit32(S[i], i)
        r["day"] = S[i].day.isoformat()
        pickle.dump(r, open(p.with_suffix(".tmp"), "wb"))
        p.with_suffix(".tmp").replace(p)
        print(f"{pos + 1}/118 {r['day']} cost4 {r['best4']['cost']:.3f} cost32 {r['best32']['cost']:.3f} {r['sec_total']:.0f}s", flush=True)


def boot_mean(x, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    m = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def report():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 18, "axes.titlesize": 20, "axes.labelsize": 19, "xtick.labelsize": 17, "ytick.labelsize": 17, "legend.fontsize": 16,
                         "axes.spines.top": False, "axes.spines.right": False})
    S, tst = world()
    P = pd.read_csv(PINN).set_index("day")
    rows = []
    for i in tst:
        p = CACHE / f"day_{i}.pkl"
        assert p.exists(), f"missing {p}"
        r = pickle.load(open(p, "rb"))
        q = P.loc[r["day"]]
        d = {"day": r["day"], "n_quotes": r["n"], "sec_32": r["sec_total"], "cpu_32": r["cpu_total"], "load1": r["load1"],
             "rmse_accel": q.rmse_accel, "cost_accel": q.cost_accel, "sec_accel": q.sec_accel, "cpu_accel": q.cpu_accel,
             "calls_accel": q.calls_accel, "rmse_4_frozen": q.rmse_exact, "cost_4_frozen": q.cost_exact, "sec_4_frozen": q.sec_exact,
             "calls_4_frozen": q.calls_exact, "cpu_4_frozen": q.cpu_exact}
        for k in PREFIX:
            d[f"rmse_{k}"], d[f"cost_{k}"], d[f"calls_{k}"], d[f"sec_{k}"] = (r[f"best{k}"][x] for x in ("rmse", "cost", "calls", "sec"))
            d[f"winner_start_{k}"] = r[f"best{k}"]["start"]
        d["calls_32"] = int(sum(x["calls"] for x in r["runs"]))
        d["runs_within_1pct_of_best"] = int(sum(1 for x in r["runs"] if x["cost"] <= 1.01 * r["best32"]["cost"]))
        rows.append(d)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "per_day.csv", index=False)
    tol = (df.cost_4 - df.cost_4_frozen).abs().max()
    assert tol < 1e-6, f"4-start prefix does not reproduce the frozen baseline (max cost diff {tol})"

    # 1. how much do more starts help the exact baseline
    t1 = []
    for k in PREFIX:
        lr = np.log(df[f"cost_{k}"] / df.cost_4)
        dr = df[f"rmse_{k}"] - df.rmse_4
        m, lo, hi = boot_mean(df[f"rmse_{k}"])
        dm, dlo, dhi = boot_mean(dr)
        lm, llo, lhi = boot_mean(lr)
        t1.append({"starts": k, "mean_rmse": m, "rmse_ci_lo": lo, "rmse_ci_hi": hi, "median_rmse": df[f"rmse_{k}"].median(), "mean_cost": df[f"cost_{k}"].mean(),
                   "rmse_minus_4start_mean": dm, "rmse_diff_ci_lo": dlo, "rmse_diff_ci_hi": dhi,
                   "wilcoxon_p_rmse_vs_4": float(wilcoxon(df[f"rmse_{k}"], df.rmse_4).pvalue) if k > 4 else np.nan,
                   "mean_log_cost_ratio_vs_4": lm, "log_cost_ci_lo": llo, "log_cost_ci_hi": lhi,
                   "mean_pct_cost_vs_4": 100 * (np.exp(lm) - 1), "days_cost_lower_by_more_than_1pct": int((lr < -0.01).sum()), "days_cost_lower_by_more_than_5pct": int((lr < -0.05).sum()),
                   "days_rmse_lower_by_more_than_0.1": int((dr < -0.1).sum()), "mean_exact_calls": df[f"calls_{k}"].mean(), "mean_wall_sec": df[f"sec_{k}"].mean()})
    T1 = pd.DataFrame(t1)
    T1.to_csv(OUT / "baseline_by_starts.csv", index=False)

    # 2. accelerated method against each baseline
    t2 = []
    for lab, k in (("4 starts (frozen baseline)", 4), ("32 starts (stronger baseline)", 32)):
        lr = np.log(df.cost_accel / df[f"cost_{k}"])
        dr = df.rmse_accel - df[f"rmse_{k}"]
        lm, llo, lhi = boot_mean(lr)
        dm, dlo, dhi = boot_mean(dr)
        sec_k = df[f"sec_{k}"] if k == 32 else df.sec_4_frozen
        t2.append({"baseline": lab, "mean_rmse_baseline": df[f"rmse_{k}"].mean(), "mean_rmse_accel": df.rmse_accel.mean(), "rmse_accel_minus_baseline": dm, "rmse_ci_lo": dlo, "rmse_ci_hi": dhi,
                   "wilcoxon_p_rmse": float(wilcoxon(df.rmse_accel, df[f"rmse_{k}"]).pvalue),
                   "mean_cost_baseline": df[f"cost_{k}"].mean(), "mean_cost_accel": df.cost_accel.mean(), "mean_pct_cost_gap": 100 * (np.exp(lm) - 1), "pct_gap_ci_lo": 100 * (np.exp(llo) - 1), "pct_gap_ci_hi": 100 * (np.exp(lhi) - 1),
                   "max_pct_cost_gap": 100 * (np.exp(lr.max()) - 1), "days_accel_cost_within_1pct_or_better": int((lr <= 0.01).sum()), "days_accel_worse_than_5pct": int((lr > 0.05).sum()),
                   "days_accel_cost_lower": int((lr < -1e-9).sum()),
                   "speedup_wall_ratio_of_means": sec_k.mean() / df.sec_accel.mean(), "speedup_wall_median_of_daily_ratios": float(np.median(sec_k / df.sec_accel)),
                   "speedup_exact_calls_ratio_of_means": df[f"calls_{k}"].mean() / df.calls_accel.mean(),
                   "mean_sec_baseline": sec_k.mean(), "mean_sec_accel": df.sec_accel.mean()})
    T2 = pd.DataFrame(t2)
    T2.to_csv(OUT / "accelerated_vs_baselines.csv", index=False)
    cpu = {"cpu_ratio_4": float(df.cpu_4_frozen.mean() / df.cpu_accel.mean()), "cpu_ratio_32": float(df.cpu_32.mean() / df.cpu_accel.mean()),
           "mean_load1_32_run": float(df.load1.mean()), "mean_sec_32_run": float(df.sec_32.mean()), "mean_sec_4_prefix_in_32_run": float(df.sec_4.mean()),
           "mean_sec_4_frozen_run": float(df.sec_4_frozen.mean())}
    json.dump({"by_starts": t1, "accelerated_vs_baselines": t2, "cpu": cpu, "n_days": len(df),
               "share_days_winner_is_beyond_first_4_starts": float((df.winner_start_32 >= 4).mean()),
               "mean_runs_within_1pct_of_best_of_32": float(df.runs_within_1pct_of_best.mean())}, open(OUT / "headline.json", "w"), indent=1, default=float)

    # figures
    C = {"a": "#1f77b4", "b": "#d95f02", "c": "#2a9d4a"}
    fig, ax = plt.subplots(1, 2, figsize=(15, 6.2))
    ax[0].errorbar(T1.starts, T1.mean_rmse, yerr=[T1.mean_rmse - T1.rmse_ci_lo, T1.rmse_ci_hi - T1.mean_rmse], marker="o", ms=10, lw=2.5, capsize=6, color=C["a"], label="exact, best of n starts")
    ax[0].axhline(df.rmse_accel.mean(), color=C["b"], ls="--", lw=2.5, label="PINN-accelerated (frozen)")
    ax[0].set_xscale("log", base=2); ax[0].set_xticks(PREFIX); ax[0].set_xticklabels(PREFIX)
    ax[0].set_xlabel("number of starts"); ax[0].set_ylabel("same-day IV RMSE (vol points)"); ax[0].legend(); ax[0].set_title("Accuracy")
    ax[1].plot(T1.starts, T1.mean_pct_cost_vs_4, marker="o", ms=10, lw=2.5, color=C["a"], label="exact vs its 4-start fit")
    ax[1].axhline(T2.mean_pct_cost_gap[0], color=C["b"], ls="--", lw=2.5, label="accelerated vs 4-start exact")
    ax[1].set_xscale("log", base=2); ax[1].set_xticks(PREFIX); ax[1].set_xticklabels(PREFIX)
    ax[1].set_xlabel("number of starts"); ax[1].set_ylabel("objective cost change (%)"); ax[1].legend(); ax[1].set_title("Objective cost (lower is better)")
    fig.tight_layout(); fig.savefig(OUT / "fig1_more_starts.png", dpi=300); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.5, 7))
    lim = [df[["cost_4", "cost_32"]].min().min() * 0.9, df[["cost_4", "cost_32"]].max().max() * 1.1]
    ax.loglog(df.cost_4, df.cost_32, "o", ms=8, color=C["a"], alpha=0.75)
    ax.plot(lim, lim, "k--", lw=1.5); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("objective cost, 4 starts"); ax.set_ylabel("objective cost, 32 starts"); ax.set_title("Per day (below line = 32 starts better)", fontsize=17)
    fig.tight_layout(); fig.savefig(OUT / "fig2_cost_4_vs_32.png", dpi=300); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(15, 6.2))
    for lab, k, c in (("vs 4-start", 4, C["a"]), ("vs 32-start", 32, C["c"])):
        ax[0].hist(100 * (df.cost_accel / df[f"cost_{k}"] - 1), bins=np.linspace(-2, 16, 37), alpha=0.6, color=c, label=lab)
    ax[0].set_xlabel("accelerated cost minus exact cost (% of exact)"); ax[0].set_ylabel("days"); ax[0].legend(); ax[0].set_title("Cost gap of the accelerated fit")
    ax[1].bar(["4 starts", "32 starts"], list(T2.speedup_wall_ratio_of_means), color=[C["a"], C["c"]])
    for x, v in enumerate(T2.speedup_wall_ratio_of_means):
        ax[1].text(x, v, f"{v:.1f}x", ha="center", va="bottom", fontsize=18)
    ax[1].set_ylabel("wall-time speed-up (x)"); ax[1].set_title("Exact baseline time / accelerated time")
    fig.tight_layout(); fig.savefig(OUT / "fig3_accelerated_vs_baselines.png", dpi=300); plt.close(fig)
    print(T1.round(4).to_string(index=False)); print(T2.round(4).T.to_string()); print(cpu)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        sh = (0, 1)
        if "--shard" in sys.argv:
            a, b = sys.argv[sys.argv.index("--shard") + 1].split("/")
            sh = (int(a), int(b))
        run(sh)
    else:
        report()
