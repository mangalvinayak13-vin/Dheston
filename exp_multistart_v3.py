"""Plain exact multi-start with the analytic Jacobian (no network): the second study of the quality-first calibration.  Protocol:
results/pinn_calib_v3/PROTOCOL_MULTISTART.md (written before any run).

    python3 exp_multistart_v3.py design --model dh|dhj [--workers N]   # DEVELOPMENT days only: choose the number of Sobol starts k, freeze
    python3 exp_multistart_v3.py test   --model dh|dhj [--workers N]   # the test days of study 1, once, fresh starts
    python3 exp_multistart_v3.py report --model dh|dhj                 # tables and headline_ms_<model>.json from the caches
    add --synthetic for the container version (results/pinn_calib_v3_synthetic/).  Needs the caches of exp_pinn_calib_v3.py (reference, test).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")                 # before numpy: one thread per worker process

import argparse
import json
import time

import numpy as np
import pandas as pd

import exp_pinn_calib_v3 as E

CP, M, calib = E.CP, E.M, E.calib

GRID = (4, 8, 16, 32, 64)
SEED_OFFSET = 7919                      # the Sobol seed is the day ordinal plus this: fresh starts, independent of the reference stage's (the day ordinal)
N_RECIPE = 4


def ms_runs(S, model: str, n_sobol: int) -> dict:
    """n_sobol Sobol starts then the exact recipe's own 4 starts, each polished to convergence with the analytic Jacobian.  Per-start costs
    (inf if a start failed), seconds and parameter vectors, in that order."""
    idx = M.thin(S, 14)
    lo, hi = (np.array(b, float) for b in calib.BOUNDS[model])
    seed = (S.day.toordinal() + SEED_OFFSET) % (2**31 - 1)
    starts = list(CP.sobol_starts(S, lo, hi, n_sobol, seed, "data")) + list(calib.starts(model, S, np.random.default_rng(0), N_RECIPE))
    costs, secs, us = [], [], []
    for u0 in starts:
        t0 = time.perf_counter()
        try:
            r = CP.polish(S, idx, u0, 2000, model, "exact", 1e-12)
            costs.append(float(r["cost"])); us.append(np.asarray(r["u"], float))
        except Exception:
            costs.append(np.inf); us.append(np.asarray(u0, float))
        secs.append(time.perf_counter() - t0)
    return {"costs": np.array(costs), "secs": np.array(secs), "us": np.array(us), "n_sobol": n_sobol, "n": S.n, "n_exp": len(S.T)}


def best_of(rec: dict, k: int) -> tuple[float, np.ndarray, float]:
    """Best cost, its parameters and the time of the method with k Sobol starts (the first k of the run) plus the recipe's starts."""
    sel = np.r_[np.arange(k), np.arange(rec["n_sobol"], len(rec["costs"]))]
    j = sel[int(np.argmin(rec["costs"][sel]))]
    return float(rec["costs"][j]), rec["us"][j], float(rec["secs"][sel].sum())


def _job(job):
    S, model, n_sobol = job
    return str(S.day), ms_runs(S, model, n_sobol)


def _check_prefix(S, model: str) -> None:
    lo, hi = (np.array(b, float) for b in calib.BOUNDS[model])
    seed = (S.day.toordinal() + SEED_OFFSET) % (2**31 - 1)
    a = CP.sobol_starts(S, lo, hi, max(GRID), seed, "data")
    b = CP.sobol_starts(S, lo, hi, 8, seed, "data")
    assert np.allclose(a[:8], b), "the Sobol sequence is not prefix-stable: k starts would not be the first k of the design run"


def design(model: str, synthetic: bool, workers: int) -> None:
    out = E.out_dir(synthetic)
    ref = E.load_cache(out / "_cache" / f"reference_{model}.pkl")
    dev, _ = E.world(model, synthetic)
    missing = [str(S.day) for S in dev if str(S.day) not in ref]
    if missing:
        raise SystemExit(f"run the reference stage of exp_pinn_calib_v3.py first ({len(missing)} design days have no reference)")
    assert all(S.day < E.SPLIT for S in dev)
    _check_prefix(dev[0], model)
    path = out / "_cache" / f"ms_design_{model}.pkl"
    res = E.load_cache(path)
    for key, rec in E.run_jobs(_job, [(S, model, max(GRID)) for S in dev if str(S.day) not in res], workers):
        res[key] = rec
        E.save_cache(res, path)
        print(f"ms design {model} {key}: best cost {rec['costs'].min():.6g} ({rec['secs'].sum():.0f}s for {len(rec['costs'])} starts)", flush=True)
    rows = []
    for k in GRID:
        for day, rec in res.items():
            rc = min(ref[day]["cost"], rec["costs"].min())
            c, _, sec = best_of(rec, k)
            rows.append({"k": k, "day": day, "log_ratio": np.log(max(c, 1e-300) / max(rc, 1e-300)), "sec": sec})
    d = pd.DataFrame(rows)
    g = d.groupby("k").agg(mean_log_ratio=("log_ratio", "mean"), worst=("log_ratio", "max"),
                           within_0p1=("log_ratio", lambda v: float(np.mean(v <= np.log(1.001)))), mean_sec=("sec", "mean"),
                           n_days=("day", "nunique")).reset_index()
    best = g.mean_log_ratio.min()
    tied = g[g.mean_log_ratio <= best + E.TIE]
    tied = tied[tied.worst <= tied.worst.min() + E.TIE].sort_values("mean_sec")
    pick = int(tied.iloc[0].k)
    g.to_csv(out / f"ms_design_{model}.csv", index=False)
    frozen = {"model": model, "method": "ms", "k": pick, "n_recipe_starts": N_RECIPE, "seed_offset": SEED_OFFSET, "synthetic": synthetic,
              "design_days": sorted({S.day.isoformat() for S in dev}), "design_table": f"ms_design_{model}.csv",
              "rule": f"lowest mean log(cost/reference) on development days; within {E.TIE} tied, broken by the worst day (within {E.TIE} tied), then the mean time"}
    (out / f"frozen_ms_{model}.json").write_text(json.dumps(frozen, indent=1))
    print(g.to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    print("frozen: k =", pick)


def test(model: str, synthetic: bool, workers: int) -> None:
    out = E.out_dir(synthetic)
    f = out / f"frozen_ms_{model}.json"
    if not f.exists():
        raise SystemExit(f"{f} is missing: run the design stage first (the test stage never chooses anything)")
    k = json.loads(f.read_text())["k"]
    _, days = E.world(model, synthetic)
    path = out / "_cache" / f"ms_test_{model}.pkl"
    res = E.load_cache(path)
    for key, rec in E.run_jobs(_job, [(S, model, k) for S in days if str(S.day) not in res or res[str(S.day)]["n_sobol"] != k], workers):
        res[key] = rec
        E.save_cache(res, path)
        print(f"ms test {model} {key}: cost {rec['costs'].min():.6g} ({rec['secs'].sum():.0f}s for {len(rec['costs'])} starts)", flush=True)


def report(model: str, synthetic: bool) -> None:
    out = E.out_dir(synthetic)
    fr = json.loads((out / f"frozen_ms_{model}.json").read_text())
    k = fr["k"]
    ref = E.load_cache(out / "_cache" / f"reference_{model}.pkl")
    old = E.load_cache(out / "_cache" / f"test_{model}.pkl")
    ms = E.load_cache(out / "_cache" / f"ms_test_{model}.pkl")
    days = sorted(set(old) & set(ms))
    if not days or any(ms[d]["n_sobol"] != k for d in days):
        raise SystemExit("no ms test results for the frozen k: run the test stage")
    methods = ("accel", "exact4_fd", "exact4_conv")
    rows = []
    for day in days:
        c_ms, u_ms, sec_ms = best_of(ms[day], k)
        S = _surface(day, model, synthetic)
        rc = min([ref[day]["cost"] if day in ref else np.inf, c_ms] + [old[day][m]["cost"] for m in methods])
        row = {"day": day, "ref_cost": rc, "ref_stage_cost": ref[day]["cost"] if day in ref else np.nan, "cost_ms": c_ms, "sec_ms": sec_ms,
               "log_ratio_ms": np.log(max(c_ms, 1e-300) / rc), "rmse_ms": CP.score(u_ms, S, M.thin(S, 14), model)["rmse"],
               "ms_beats_reference_stage": bool(c_ms < ref[day]["cost"] * (1 - 1e-9)) if day in ref else False,
               "ref_rmse": ref[day]["rmse"] if day in ref else np.nan}
        for m in methods:
            row.update({f"cost_{m}": old[day][m]["cost"], f"log_ratio_{m}": np.log(max(old[day][m]["cost"], 1e-300) / rc), f"rmse_{m}": old[day][m]["rmse"],
                        f"sec_{m}": old[day][m]["sec"]})
        rows.append(row)
    d = pd.DataFrame(rows)
    d.to_csv(out / f"per_day_ms_{model}.csv", index=False)
    q = []
    for m in ("ms",) + methods:
        lr = d[f"log_ratio_{m}"].to_numpy()
        mean, lo, hi = E._boot(lr)
        q.append({"method": m, "k": k if m == "ms" else np.nan, "n_days": len(d), "mean_log_ratio": mean, "ci_lo": lo, "ci_hi": hi,
                  "share_within_0.1pct": float(np.mean(lr <= np.log(1.001))), "share_within_1pct": float(np.mean(lr <= np.log(1.01))),
                  "worst_log_ratio": float(lr.max()), "mean_rmse": float(d[f"rmse_{m}"].mean()),
                  "mean_rmse_minus_ref": float(np.nanmean((d[f"rmse_{m}"] - d.ref_rmse).to_numpy())), "mean_sec": float(d[f"sec_{m}"].mean())})
    qt = pd.DataFrame(q)
    diff = (d.log_ratio_ms - d.log_ratio_accel).to_numpy()
    rel = (d.cost_ms - d.cost_accel) / d.cost_accel
    paired = {"mean_diff_ms_minus_accel": E._boot(diff), "days_ms_better": int((rel < -1e-6).sum()), "days_ms_worse": int((rel > 1e-6).sum()),
              "days_ms_beats_reference_stage": int(d.ms_beats_reference_stage.sum())}
    qt.to_csv(out / f"quality_ms_{model}.csv", index=False)
    a = qt[qt.method == "ms"].iloc[0]
    verdict = {"mean_log_ratio": bool(a.mean_log_ratio <= E.TARGETS["mean_log_ratio_max"]),
               "share_within_0.1pct": bool(a["share_within_0.1pct"] >= E.TARGETS["share_within_0.1pct_min"]),
               "worst_day": bool(a.worst_log_ratio <= np.log(1 + E.TARGETS["worst_ratio_max"]))}
    (out / f"headline_ms_{model}.json").write_text(json.dumps({"model": model, "synthetic": synthetic, "frozen": fr, "targets": E.TARGETS, "pass": verdict,
                                                                "quality": q, "paired_ms_vs_accel": paired}, indent=1, default=float))
    pd.set_option("display.width", 220)
    print(qt.to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    print("paired ms vs accel:", paired)
    print("pre-registered targets met:", verdict)


_SURF: dict = {}


def _surface(day: str, model: str, synthetic: bool):
    key = (model, synthetic)
    if key not in _SURF:
        dev, test_days = E.world(model, synthetic)
        _SURF[key] = {str(S.day): S for S in dev + test_days}
    return _SURF[key][day]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["design", "test", "report"])
    ap.add_argument("--model", choices=["dh", "dhj"], default="dh")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--workers", type=int, default=E.WORKERS)
    a = ap.parse_args()
    if a.stage == "report":
        report(a.model, a.synthetic)
    else:
        {"design": design, "test": test}[a.stage](a.model, a.synthetic, a.workers)
