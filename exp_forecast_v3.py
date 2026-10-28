"""End-to-end check of the v3 calibration (plan Step 6): do better calibrations give better next-day forecasts?

    python3 exp_forecast_v3.py run    --model dhj --method accel|exact4_fd|exact4_conv [--days sample|all]
    python3 exp_forecast_v3.py report --model dhj
    add --synthetic for jump-model markets on consecutive days (the container check; results/pinn_calib_v3_synthetic/)

For every test day t whose next trading day t+1 is at most 5 days later (as dh2.evalpairs.consecutive): an INDEPENDENT fit of day t by the method
  accel        the frozen v3 accelerated fit (results/pinn_calib_v3/frozen_config_<model>.json), warm-started from the previous day's solution when the
               previous trading day was also fitted (days 'all')
  exact4_fd    dh2.calib.fit_day as published (4 starts, finite differences, 120 evaluations)
  exact4_conv  the same starts with the analytic Jacobian (dh2/pricegrad.py), run to convergence
then the forecasts of day t+1 exactly as hybrids.py builds them: carry (today's model on tomorrow's quotes) and carry_res (+ yesterday's misfit,
carried in log-moneyness), scored by dh2.evalpairs.score (next-day implied-vol RMSE over all quotes) next to the two model-free benchmarks
(yesterday's smile, the time-scaled smile).  The walk-forward headline (jump model + misfit 1.034 on 2022-2026, results/tables/forecast_scores.csv)
used a structure/state walk-forward; DECISIONS.md decision 11 found independent daily jump fits forecast better on 118 days (1.142 vs 1.254 without
misfit), and this is the full-period test of that, with the better calibration.
Days 'sample' = the 118 paired test days (every 10th test trading day) and their next days; 'all' = every consecutive test pair.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import exp_pinn_calib_v3 as V3                                # noqa: E402  (worlds, caches, surrogates, frozen choice)
from dh2 import calib, calib_pinn as CP, evalpairs as EP     # noqa: E402

METHODS = ("accel", "exact4_fd", "exact4_conv")


def pairs(model: str, synthetic: bool, days: str):
    """(S0, S1) consecutive pairs in the test period."""
    if synthetic:
        jm = pd.read_csv(ROOT / "outputs" / "parameters_dhj_main.csv", parse_dates=["date"])
        jm["day"] = jm.date.dt.date
        cols = ["v0_slow", "kappa_slow", "theta_slow", "xi_slow", "rho_slow", "v0_fast", "kappa_fast", "theta_fast", "xi_fast", "rho_fast", "jump_rate",
                "jump_mean", "jump_sd"]
        t = jm[jm.day >= V3.SPLIT].reset_index(drop=True)
        idx = range(0, len(t) - 1, 10 if days == "sample" else 1)
        out = []
        for i in idx:
            d0, d1 = t.day[i], t.day[i + 1]
            if (d1 - d0).days > 5:
                continue
            mk = lambda j, d: V3._synthetic_surface("dhj", t.loc[j, cols].to_numpy(float), d, 7, 300, np.random.default_rng(d.toordinal()))
            out.append((mk(i, d0), mk(i + 1, d1)))
        return out[:V3.NDAYS] if V3.NDAYS else out
    from dh2.data import load_all
    S = load_all()
    test = [i for i, s in enumerate(S) if s.day >= V3.SPLIT]
    chosen = test[::10] if days == "sample" else test
    out = [(S[i], S[i + 1]) for i in chosen if i + 1 < len(S) and (S[i + 1].day - S[i].day).days <= 5]
    return out[:V3.NDAYS] if V3.NDAYS else out


def run(model: str, method: str, days: str, synthetic: bool) -> None:
    out = V3.out_dir(synthetic)
    path = out / "_cache" / f"forecast_{model}_{method}_{days}.pkl"
    res = V3.load_cache(path)
    sur = cfg = None
    if method == "accel":
        fr, cfg = V3.load_frozen(model, synthetic)
        sur = V3.load_surrogate(fr["surrogate"], model)
    prev_day, prev_u = None, None
    for S0, S1 in pairs(model, synthetic, days):
        key = str(S0.day)
        if key in res:
            prev_day, prev_u = S0.day, res[key]["u"]
            continue
        t0 = time.perf_counter()
        if method == "accel":
            warm = prev_u if (days == "all" and prev_day is not None and 0 < (S0.day - prev_day).days <= 5) else None
            f = CP.fit_day_pinn(sur, S0, cfg, warm_start=warm)
        elif method == "exact4_fd":
            f = CP.fit_day_exact(S0, model=model)
        else:
            f = CP.fit_day_exact(S0, model=model, jac="exact", tol=1e-12, max_nfev=2000)
        x = calib.to_phys(model, f["u"])
        carry = EP.pred_model(model, x, S1)
        resid0 = S0.iv - EP.pred_model(model, x, S0)
        r = EP.carry_values(S0, S1, resid0)
        carry_res = carry + np.where(np.isfinite(r), r, 0.0)
        res[key] = {"u": np.asarray(f["u"], float), "cost": float(f["cost"]), "sec": time.perf_counter() - t0, "day1": str(S1.day),
                    "carry": EP.score(carry, S1)["rmse"], "carry_res": EP.score(carry_res, S1)["rmse"],
                    "smile": EP.score(EP.pred_last_smile(S0, S1), S1)["rmse"], "smile_scaled": EP.score(EP.pred_smile_scaled(S0, S1), S1)["rmse"]}
        V3.save_cache(res, path)
        prev_day, prev_u = S0.day, res[key]["u"]
        print(f"forecast {model} {method} {key}: carry {res[key]['carry']:.3f} carry_res {res[key]['carry_res']:.3f} "
              f"smile_scaled {res[key]['smile_scaled']:.3f} ({res[key]['sec']:.0f}s)", flush=True)


def report(model: str, synthetic: bool) -> None:
    out = V3.out_dir(synthetic)
    rows = []
    for f in sorted((out / "_cache").glob(f"forecast_{model}_*.pkl")):
        method, days = f.stem[len(f"forecast_{model}_"):].rsplit("_", 1)        # method names contain underscores (exact4_fd)
        for day, r in V3.load_cache(f).items():
            rows.append({"method": method, "days": days, "day": day, **{k: r[k] for k in ("carry", "carry_res", "smile", "smile_scaled", "cost", "sec")}})
    if not rows:
        raise SystemExit("no forecast results")
    d = pd.DataFrame(rows)
    d.to_csv(out / f"forecast_per_day_{model}.csv", index=False)
    summ = []
    for (m, dd), g in d.groupby(["method", "days"]):
        for v in ("carry", "carry_res", "smile", "smile_scaled"):
            mean, lo, hi = V3._boot(g[v].dropna())
            diff = (g[v] - g["smile_scaled"]).dropna()
            dm, dlo, dhi = V3._boot(diff)
            summ.append({"method": m, "days": dd, "variant": v, "n_days": int(g[v].notna().sum()), "mean_rmse": mean, "ci_lo": lo, "ci_hi": hi,
                         "minus_smile_scaled": dm, "diff_ci_lo": dlo, "diff_ci_hi": dhi})
    s = pd.DataFrame(summ)
    s.to_csv(out / f"forecast_summary_{model}.csv", index=False)
    pd.set_option("display.width", 200)
    print(s.to_string(index=False, float_format=lambda v: f"{v:.4f}"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["run", "report"])
    ap.add_argument("--model", choices=["dh", "dhj"], default="dhj")
    ap.add_argument("--method", choices=list(METHODS), default="accel")
    ap.add_argument("--days", choices=["sample", "all"], default="sample")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    run(a.model, a.method, a.days, a.synthetic) if a.stage == "run" else report(a.model, a.synthetic)
