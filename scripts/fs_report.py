"""Report on the full-sample runs, from whatever has finished.   python3 scripts/fs_report.py [task ...]    (default: all)

For each task it (1) regenerates the original script's outputs on the finished days (FS_PARTIAL=1: never computes), into
results/full_sample/<task>/raw/, then (2) writes results/full_sample/<task>/summary.csv (full-sample numbers beside the 118-day numbers, same
columns, intervals, days done) and results/full_sample/<task>/README.md (marked PARTIAL while days are missing).
The 'days done' count is the longest finished prefix of the fixed, seeded, year-stratified order (results/full_sample/order.csv), so it is a
random sample at every stage.  Nothing is computed here except bootstrap intervals; 118-day numbers are read from the existing results.
"""
import os
import subprocess
import sys
import time
import traceback

import numpy as np
import pandas as pd

import c2_common as C
import fs_common as F

TASKS = ["daily_fits", "pinn_calib", "attribution", "buckets", "crosssection", "identifiability"]
SCRIPT = {"daily_fits": ["scripts/fs_daily_fits.py"], "attribution": ["scripts/fs_attribution.py"], "buckets": ["scripts/fs_buckets.py"],
          "crosssection": ["scripts/fs_crosssection.py"], "identifiability": ["scripts/fs_identifiability.py"], "pinn_calib": ["scripts/fs_pinn_calib.py", "report"]}
NEED = {"daily_fits": "fits", "attribution": "attribution", "buckets": "buckets", "crosssection": "crosssection", "identifiability": "identifiability"}
OLD = C.RES
S_ALL = None


def world():
    global S_ALL
    if S_ALL is None:
        S_ALL = C.load_all()
    S = S_ALL
    return S, F.build_order(S)


def md(df: pd.DataFrame, fmt: dict | None = None, nd: int = 3) -> str:
    fmt = fmt or {}
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if not np.isfinite(v) else (fmt[c](v) if c in fmt else (f"{v:.{nd}g}" if abs(v) < 1e-3 and v != 0 else f"{v:.{nd}f}")))
            elif isinstance(v, (int, np.integer)):
                cells.append(str(int(v)))
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def side(new: pd.DataFrame, old: pd.DataFrame, keys: list, cols: list) -> pd.DataFrame:
    cols = [c for c in cols if c in new.columns and c in old.columns]
    a = new[keys + cols].rename(columns={c: f"full_{c}" for c in cols})
    b = old[keys + cols].rename(columns={c: f"d118_{c}" for c in cols})
    m = a.merge(b, on=keys, how="outer", sort=False)
    order = keys + [f"{p}_{c}" for c in cols for p in ("full", "d118")]
    return m[order]


def width(df, lo, hi, name):
    for p in ("full", "d118"):
        if f"{p}_{lo}" in df and f"{p}_{hi}" in df:
            df[f"{p}_{name}"] = df[f"{p}_{hi}"] - df[f"{p}_{lo}"]
    return df


def header(task, n_used, n_finished, total, extra=""):
    partial = n_finished < total
    state = (f"**PARTIAL: {n_used:,} of {total:,} test-period days done** ({100 * n_used / total:.1f}%)" if partial
             else f"**COMPLETE: all {total:,} test-period days done**")
    L = [f"# Full-sample run: {task}\n", f"Generated {time.strftime('%Y-%m-%d %H:%M')} by `scripts/fs_report.py`. {state}.\n",
         "Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the "
         "test period at every stage; numbers below use the finished days only" + (f" ({n_finished:,} days have results, {n_used:,} form an unbroken prefix of the order and are used)" if n_finished != n_used else "") + ". "
         "Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day "
         "(a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.\n"]
    if extra:
        L.append(extra + "\n")
    return L


def run_raw(task):
    env = dict(os.environ, FS_PARTIAL="1")
    log = F.ROOT / "logs" / f"fs_report_{task}{'_smoke' if F.SMOKE else ''}.log"
    with open(log, "w") as f:
        p = subprocess.run([sys.executable, "-I" if False else "-u"] + SCRIPT[task], cwd=F.ROOT, env=env, stdout=f, stderr=subprocess.STDOUT)
    return p.returncode, log


def write(task, summary, L, extra_files=None):
    d = F.FS / task
    d.mkdir(parents=True, exist_ok=True)
    summary.to_csv(d / "summary.csv", index=False)
    for nm, df in (extra_files or {}).items():
        df.to_csv(d / nm, index=False)
    (d / "README.md").write_text("\n".join(L) + "\n")


# ------------------------------------------------------------------ tasks
def rep_daily_fits(S, order):
    n_fin = F.n_done_days(order, "fits")
    pre = F.complete_prefix(order, "fits")
    if not pre:
        return None
    new = {(m, i): F.load_one("daily_fits", (m, i)) for i in pre for m in C.MODELS}
    import pickle
    old = pickle.load(open(OLD / "_cache" / "daily_fits_v1.pkl", "rb"))
    rows = []
    for m in C.MODELS:
        for tag, src, ids in (("full", new, pre), ("d118", old, sorted({i for (mm, i) in old}))):
            pass
        r = {"model": m}
        for tag, src, ids in (("full", new, pre), ("d118", old, sorted({i for (mm, i) in old}))):
            ok = [src[(m, i)] for i in ids if (m, i) in src and "error" not in src[(m, i)]]
            for col, key in (("same_day", "rmse_in"), ("next_day", "rmse_next")):
                v = np.array([x[key] for x in ok], float)
                mean, lo, hi = C.boot_ci(v)
                r.update({f"{tag}_{col}_mean": mean, f"{tag}_{col}_lo": lo, f"{tag}_{col}_hi": hi, f"{tag}_{col}_width": hi - lo,
                          f"{tag}_{col}_n_days": int(np.isfinite(v).sum())})
        rows.append(r)
    sm = pd.DataFrame(rows)
    L = header("independent daily fits (bs, heston, dh, dhj)", len(pre), n_fin, len(order))
    L.append("Independent same-day fits with `dh2.calib.fit_day` (4 starts); same-day = IV RMSE (vol points) of day t's fit on day t, next-day = the same parameters carried to day t+1. "
             "Mean over days with 95% bootstrap interval (resampling days).\n")
    cols = ["model"] + [f"{t}_{c}_{s}" for c in ("same_day", "next_day") for t in ("full", "d118") for s in ("mean", "lo", "hi", "n_days")]
    L.append(md(sm[cols], nd=3))
    L.append("\nInterval width (hi - lo), full vs 118-day: " + "; ".join(
        f"{r.model} next-day {r.full_next_day_width:.3f} vs {r.d118_next_day_width:.3f}" for r in sm.itertuples()) + ".\n")
    return sm, L, {}


def rep_attribution(S, order):
    raw = F.FS / "attribution" / "raw"
    n_fin = F.n_done_days(order, "attribution")
    pre = F.complete_prefix(order, "attribution")
    if not pre or not (raw / "waterfall.csv").exists():
        return None
    new = pd.read_csv(raw / "waterfall.csv")
    old = pd.read_csv(OLD / "attribution" / "waterfall.csv")
    cols = ["n_days_in", "n_days_oos", "in_mean", "in_lo", "in_hi", "oos_mean", "oos_lo", "oos_hi", "in_delta_vs_prev", "in_delta_lo", "in_delta_hi",
            "oos_delta_vs_prev", "oos_delta_lo", "oos_delta_hi", "oos_wilcoxon_p", "oos_days_improved", "oos_cum_vs_step0"]
    sm = side(new, old, ["label"], cols)
    sm.insert(0, "step", [new.set_index("label").step.get(l, old.set_index("label").step.get(l)) for l in sm.label])
    sm = width(width(sm, "in_lo", "in_hi", "in_width"), "oos_lo", "oos_hi", "oos_width")
    sm = width(width(sm, "oos_delta_lo", "oos_delta_hi", "oos_delta_width"), "in_delta_lo", "in_delta_hi", "in_delta_width")
    steps = sm[sm.step.astype(str) != "ref"]
    L = header("attribution waterfall (DH1 -> DH2.0)", len(pre), n_fin, len(order),
               "Seven steps, each adds one fix to the one before, measured on the same days (implied-vol RMSE, vol points; same-day = in-sample, next-day = parameters carried to day t+1). "
               "Paired step changes: mean difference to the previous step with a 95% bootstrap interval over days; p = two-sided paired Wilcoxon against the previous step.")
    show = ["step", "label", "full_oos_mean", "full_oos_lo", "full_oos_hi", "d118_oos_mean", "d118_oos_lo", "d118_oos_hi", "full_oos_delta_vs_prev", "full_oos_delta_lo",
            "full_oos_delta_hi", "d118_oos_delta_vs_prev", "d118_oos_delta_lo", "d118_oos_delta_hi", "full_oos_wilcoxon_p"]
    L.append("## Next-day error and paired step changes (full sample beside 118-day)\n")
    L.append(md(sm[[c for c in show if c in sm]]))
    show2 = ["step", "label", "full_in_mean", "full_in_lo", "full_in_hi", "d118_in_mean", "d118_in_lo", "d118_in_hi", "full_in_delta_vs_prev", "full_in_delta_lo", "full_in_delta_hi",
             "d118_in_delta_vs_prev", "d118_in_delta_lo", "d118_in_delta_hi"]
    L.append("\n## Same-day (in-sample) error and paired step changes\n")
    L.append(md(sm[[c for c in show2 if c in sm]]))
    if "full_oos_delta_width" in steps and "d118_oos_delta_width" in steps:
        pairs = sm[sm.step.astype(str).isin([str(k) for k in range(1, 7)])]
        L.append(f"\nMean width of the paired next-day step-change interval: full {pairs.full_oos_delta_width.mean():.3f} vs 118-day {pairs.d118_oos_delta_width.mean():.3f} vol points.\n")
    L.append("\nThe original script's own README for the full-sample run (more detail, replication check, data differences, by-year table) is `raw/README.md`; "
             "figure `raw/waterfall.png`; per-day numbers `raw/per_day.csv`.\n")
    return sm, L, {}


def rep_buckets(S, order):
    raw = F.FS / "buckets" / "raw"
    n_fin = F.n_done_days(order, "buckets")
    pre = F.complete_prefix(order, "buckets")
    if not pre or not (raw / "bucket_summary.csv").exists():
        return None
    new, old = pd.read_csv(raw / "bucket_summary.csv"), pd.read_csv(OLD / "buckets" / "bucket_summary.csv")
    sm = side(new, old, ["model"], ["pooled_iv_rmse_pts", "n_quotes"])
    cells = side(pd.read_csv(raw / "bucket_rmse.csv"), pd.read_csv(OLD / "buckets" / "bucket_rmse.csv"),
                 ["model", "maturity_bucket", "moneyness_bucket"], ["n_quotes", "rmse_pts", "bias_pts", "mae_pts"])
    cells["rmse_change_full_minus_118"] = cells.full_rmse_pts - cells.d118_rmse_pts
    L = header("per-bucket in-sample implied-vol errors", len(pre), n_fin, len(order),
               "Pooled implied-vol RMSE (vol points) over all quotes of the finished days, by model; bucket cells (moneyness x maturity) are in `bucket_cells_compare.csv`. "
               "The script gives no confidence intervals for buckets (quotes within a day are not independent); the larger sample simply pools more days.")
    L.append(md(sm))
    big = cells[(cells.full_n_quotes >= 40) & (cells.d118_n_quotes >= 40)].copy()
    big["abs"] = big.rmse_change_full_minus_118.abs()
    if len(big):
        L.append(f"\nOver {len(big)} model-cells with at least 40 quotes in both samples, the median absolute change in bucket RMSE (full minus 118-day) is {big['abs'].median():.3f} vol points, the largest {big['abs'].max():.3f}.\n")
    L.append("\nThe original script's README for the full sample (highlights, all heat-map tables) is `raw/README.md`; figures `raw/heatmaps_rmse.png`, `raw/heatmaps_counts.png`.\n")
    return sm, L, {"bucket_cells_compare.csv": cells}


def rep_cross(S, order):
    raw = F.FS / "crosssection" / "raw"
    n_fin = F.n_done_days(order, "crosssection")
    pre = F.complete_prefix(order, "crosssection")
    if not pre or not (raw / "summary.csv").exists():
        return None
    new, old = pd.read_csv(raw / "summary.csv"), pd.read_csv(OLD / "crosssection" / "summary.csv")
    sm = side(new, old, ["setting", "model"], ["n_days", "mean_iv_rmse", "ci95_lo", "ci95_hi", "median", "p90"])
    sm = width(sm, "ci95_lo", "ci95_hi", "ci95_width")
    pr = side(pd.read_csv(raw / "pairs.csv"), pd.read_csv(OLD / "crosssection" / "pairs.csv"), ["setting", "model_a", "model_b"],
              ["n_days", "mean_diff_b_minus_a", "diff_ci95_lo", "diff_ci95_hi", "days_b_better", "wilcoxon_p"])
    pr = width(pr, "diff_ci95_lo", "diff_ci95_hi", "diff_width")
    L = header("cross-sectional out-of-sample tests", len(pre), n_fin, len(order),
               "Held-out implied-vol RMSE (vol points): random 80/20 split by expiry (3 seeds averaged) and fit-on-expiries-<=60-days / score-on-longer. Mean over days with 95% bootstrap interval.")
    L.append("## Per model\n")
    L.append(md(sm[["setting", "model", "full_n_days", "d118_n_days", "full_mean_iv_rmse", "full_ci95_lo", "full_ci95_hi", "d118_mean_iv_rmse", "d118_ci95_lo", "d118_ci95_hi",
                    "full_ci95_width", "d118_ci95_width"]]))
    L.append("\n## Paired differences (b minus a; negative = b better)\n")
    L.append(md(pr[["setting", "model_a", "model_b", "full_mean_diff_b_minus_a", "full_diff_ci95_lo", "full_diff_ci95_hi", "d118_mean_diff_b_minus_a", "d118_diff_ci95_lo",
                    "d118_diff_ci95_hi", "full_days_b_better", "full_n_days", "d118_days_b_better", "d118_n_days", "full_wilcoxon_p", "d118_wilcoxon_p"]]))
    L.append("\nFull per-split/per-day detail and the original script's README: `raw/` (`raw/README.md`, `raw/per_day.csv`, `raw/per_split.csv`, `raw/crosssection.png`).\n")
    return sm, L, {"pairs_compare.csv": pr}


def rep_ident(S, order):
    raw = F.FS / "identifiability" / "raw"
    n_fin = F.n_done_days(order, "identifiability")
    pre = F.complete_prefix(order, "identifiability")
    if not pre or not (raw / "summary.csv").exists():
        return None
    new, old = pd.read_csv(raw / "summary.csv"), pd.read_csv(OLD / "identifiability" / "summary.csv")
    cols = [c for c in new.columns if c != "model" and c in old.columns]
    sm = side(new, old, ["model"], cols)
    par = side(pd.read_csv(raw / "per_parameter.csv"), pd.read_csv(OLD / "identifiability" / "per_parameter.csv"), ["model", "parameter"],
               ["share_days_within_2pct_of_bound", "share_days_within_0p3pct_of_bound", "optimum_position_median", "median_se_over_range_ls", "share_days_se_exceeds_10pct_range_ls"])
    L = header("identifiability (dh and dhj, 16-start fits, Jacobian conditioning, bounds, distinct optima)", len(pre), n_fin, len(order),
               "Summary statistics per model are means/medians/shares over days (the script reports no intervals for them). Per-parameter bound shares are in `parameter_compare.csv`.")
    key = ["days", "median_cond_colnorm_ls", "median_cond_range_ls", "median_effective_rank_ls", "share_params_within_2pct_of_bound", "share_days_with_a_param_at_bound",
           "share_params_within_0p3pct_of_bound", "mean_starts_within_1pct_of_best", "mean_distinct_sets_tol5", "share_days_2plus_distinct_sets_tol5", "median_param_se_over_range_ls"]
    rows = []
    for _, r in sm.iterrows():
        for k in key:
            if f"full_{k}" in sm:
                rows.append({"model": r.model, "statistic": k, "full": r[f"full_{k}"], "d118": r[f"d118_{k}"]})
    L.append(md(pd.DataFrame(rows)))
    L.append("\nAll statistics: `summary.csv`. Original script README for the full sample: `raw/README.md`; figure `raw/identifiability.png`.\n")
    return sm, L, {"parameter_compare.csv": par}


def rep_pinn(S, order):
    import json
    import pickle
    p = F.CACHE_FULL / "pinn_calib" / "test_days.pkl"
    if not p.exists():
        return None
    n_done = len(pickle.load(open(p, "rb")))
    raw = F.FS / "pinn_calib" / "raw"
    if n_done == 0 or not (raw / "headline.json").exists():
        return None
    new = json.load(open(raw / "headline.json"))
    old = json.load(open(OLD / "pinn_calib" / "headline.json"))
    skip = ("frozen_config",)

    def flat(d, pre=""):
        o = {}
        for k, v in d.items():
            if pre == "" and k in skip:
                continue
            if isinstance(v, dict):
                o.update(flat(v, pre + k + "."))
            elif isinstance(v, (int, float)):
                o[pre + k] = float(v)
        return o
    fn, fo = flat(new), flat(old)
    names = [k for k in fn if k in fo]
    sm = pd.DataFrame({"metric": names, "full": [fn[k] for k in names], "d118": [fo[k] for k in names]})
    L = header("PINN-accelerated calibration (frozen method, test stage)", n_done, n_done, len(order),
               "The frozen configuration (`results/pinn_calib/frozen_config.json`, chosen on development days) is applied unchanged. Exact = Phase-3 recipe with the exact pricer; "
               "accelerated = surrogate stage + exact re-rank/correction + polish. Intervals are 95% bootstrap over days.\n\n"
               "**Timing caveat:** the wall-clock speed-ups depend on machine load; this run shares the laptop with a GPU/CPU-heavy tuning job, so absolute seconds are not comparable to the 118-day run; "
               "the call ratio (number of exact pricer calls) is load-independent. Load per day is recorded in `raw/per_day.csv` and summarised in `raw/timing_by_load.csv`.")
    sel = sm[sm.metric.str.match(r"^(rmse_mean|rmse_median|speedup|call_ratio|worse_days|box_exact|share_days|mean_share|n_days|load\.)")]
    L.append(md(sel, nd=4))
    L.append("\nAll headline numbers: `summary.csv`. Tables/figures from the original report stage: `raw/` (e.g. `raw/accuracy_paired.csv`, `raw/speedup.csv`, `raw/fig*.png`).\n")
    return sm, L, {}


REPS = {"daily_fits": rep_daily_fits, "pinn_calib": rep_pinn, "attribution": rep_attribution, "buckets": rep_buckets, "crosssection": rep_cross,
        "identifiability": rep_ident}


def main():
    tasks = [t for t in sys.argv[1:] if t in TASKS] or TASKS
    S, order = world()
    status = []
    for t in tasks:
        t0 = time.time()
        try:
            if t == "pinn_calib":
                import pickle
                p = F.CACHE_FULL / "pinn_calib" / "test_days.pkl"
                n = len(pickle.load(open(p, "rb"))) if p.exists() else 0
                if n == 0:
                    print(f"[{t}] no days finished yet", flush=True)
                    continue
            elif t != "daily_fits":
                if not F.complete_prefix(order, NEED[t]):
                    print(f"[{t}] no days finished yet", flush=True)
                    continue
            if t != "daily_fits":
                rc, log = run_raw(t)
                if rc != 0:
                    print(f"[{t}] raw regeneration failed rc={rc}, see {log}", flush=True)
                    d = F.FS / t
                    d.mkdir(parents=True, exist_ok=True)
                    (d / "REPORT_ERROR.txt").write_text(f"raw regeneration failed (rc={rc}) at {time.ctime()}; log: {log}\n")
                    continue
            out = REPS[t](S, order)
            if out is None:
                print(f"[{t}] nothing to report yet", flush=True)
                continue
            sm, L, extra = out
            write(t, sm, L, extra)
            err = F.FS / t / "REPORT_ERROR.txt"
            if err.exists():
                err.unlink()
            n_used = len(F.complete_prefix(order, NEED[t])) if t in NEED else n
            status.append({"task": t, "days_used": n_used, "total_days": len(order), "updated": time.ctime()})
            print(f"[{t}] report written ({n_used}/{len(order)} days) in {time.time() - t0:.0f}s", flush=True)
        except Exception:
            traceback.print_exc()
            print(f"[{t}] report failed", flush=True)
    if status:
        p = F.FS / "progress_summary.csv"
        old = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["task", "days_used", "total_days", "updated"])
        new = pd.concat([old[~old.task.isin([s["task"] for s in status])], pd.DataFrame(status)])
        new.to_csv(p, index=False)


if __name__ == "__main__":
    main()
