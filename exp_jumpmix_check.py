"""Check of the Merton mixing (dh2/pinn2/jumpmix.py) on every fitted jump-model day (outputs/parameters_dhj_main.csv, 2,430 days).

    python3 exp_jumpmix_check.py [--limit N] [--workers 4] [--ckpts GLOB --tag NAME] [--max-minutes M]   -> results/pinn_jumpmix/{per_day, summary}[_NAME].csv

Every finished day is cached in results/pinn_jumpmix/_cache/days[_NAME]/, so a stopped run (--max-minutes, or killed) continues where it left off.
All 2,430 days cost about 5 CPU hours, nearly all of it the independent COS pricer of Part A on the correction grid.

Part A, the quadrature alone: the mixing with the EXACT diffusion pricer plugged in (ExactDiffusion, COS backend) against the exact jump-model
price (dh2/cos.py with the same Merton term).  Both sides are the same independent COS pricer, so the difference is the mixing's own error
(Poisson truncation, the correction grid, the cubic interpolation).  Maturities 3 days to 2 years.
Part B, the network through the mixing: for the days whose diffusion part lies inside the network's training box, the mixing with a seed
ensemble (default: the 3-seed 400k hybrid of results/pinn2, m1longema400k_hybrid_r3_s0-2; --ckpts 'results/pinn_wide/checkpoints/wide_*.pt' for
the wide box) against the same exact price, maturities up to the box's tau_hi (0.6 years for results/pinn2, capped at 2 years).  Most jump-model
days lie OUTSIDE the results/pinn2 box (xi_fast below 1.486), which is why the wide-box surrogate is needed.
Error = |implied vol of the mixed price - implied vol of the exact price| in volatility points, for out-of-the-money prices of at least Rs 1 on a
25,000 strike (normalised 4e-5, the data filter) and, separately, at least Rs 0.05 (2e-6).  Strikes |ln(K/F)| <= 0.22 (the data filter).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results" / "pinn_jumpmix"
TAU_A = np.array([3, 7, 14, 30, 60, 120, 240, 365, 730]) / 365.0
TAU_B = np.array([3, 7, 14, 30, 60, 120, 210, 365, 730]) / 365.0     # cut at the ensemble's tau_hi
X = np.linspace(-0.22, 0.22, 15)
FLOOR_RS1, FLOOR_RS005 = 4e-5, 2e-6
CKPTS = [ROOT / "results" / "pinn2" / "checkpoints" / f"m1longema400k_hybrid_r3_s{s}.pt" for s in range(3)]
if os.environ.get("JUMPMIX_CKPTS"):                                  # set by --ckpts (the worker processes read it)
    CKPTS = sorted(ROOT.glob(os.environ["JUMPMIX_CKPTS"]))
_NET = {}


def day_params(row) -> tuple:
    th = np.array([row.kappa_slow, row.theta_slow, row.xi_slow, row.rho_slow, row.kappa_fast, row.theta_fast, row.xi_fast, row.rho_fast], float)
    return th, float(row.v0_slow), float(row.v0_fast), float(row.jump_rate), float(row.jump_mean), float(row.jump_sd)


def _errors(um, ue, tau):
    from dh2.pinn import data as D
    otm = D.exact_otm(ue, X)
    t = np.full_like(X, tau)
    ivm = D.implied_vol_unit(np.maximum(D.exact_otm(um, X), 1e-14), X, t)
    ive = D.implied_vol_unit(np.maximum(otm, 1e-14), X, t)
    return 100.0 * np.abs(ivm - ive), otm


def check_day(args):
    i, row = args
    import torch
    torch.set_num_threads(1)
    from dh2.pinn2 import jumpmix as JM
    th, v1, v2, lam, mu, dl = day_params(row)
    recs = []
    exact_mix = JM.JumpMixSurrogate(JM.ExactDiffusion("cos"))
    for tau in TAU_A:
        ue = JM.exact_jump_call(th, v1, v2, tau, lam, mu, dl, X, backend="cos")
        um = exact_mix.price_normalized(X, v1, v2, tau, th, lam, mu, dl)
        err, otm = _errors(um, ue, tau)
        for k in range(len(X)):
            recs.append(("A", row.date, tau, X[k], otm[k], err[k]))
    if "net" not in _NET:
        from dh2.pinn.surrogate import EnsembleSurrogate
        _NET["net"] = JM.JumpMixSurrogate(EnsembleSurrogate.load(CKPTS))
    net = _NET["net"]
    inside = bool(net.in_domain(0.0, v1, v2, 0.1, th)[0])
    if inside:
        for tau in TAU_B[TAU_B <= net.domain["tau_hi"] + 1e-12]:
            ue = JM.exact_jump_call(th, v1, v2, tau, lam, mu, dl, X, backend="cos")
            um = net.price_normalized(X, v1, v2, tau, th, lam, mu, dl)
            err, otm = _errors(um, ue, tau)
            for k in range(len(X)):
                recs.append(("B", row.date, tau, X[k], otm[k], err[k]))
    return i, recs


def summarise(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for part in ("A", "B"):
        d = df[df.part == part]
        if d.empty:
            continue
        for floor_name, floor in (("Rs1", FLOOR_RS1), ("Rs0.05", FLOOR_RS005)):
            dd = d[d.otm >= floor]
            for tau, g in list(dd.groupby("tau_days")) + [("all", dd)]:
                e = g.err.dropna()
                rows.append({"part": part, "price_floor": floor_name, "tau_days": tau, "n_days": g.date.nunique(), "n_quotes": len(e),
                             "mean": e.mean(), "p95": e.quantile(0.95), "p99": e.quantile(0.99), "max": e.max(),
                             "n_not_invertible": int(g.err.isna().sum())})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--ckpts", default="", help="glob of the ensemble's checkpoints, relative to the repository root")
    ap.add_argument("--tag", default="")
    ap.add_argument("--max-minutes", type=float, default=0.0, help="stop cleanly after this long; a rerun continues from the per-day cache")
    a = ap.parse_args()
    if a.ckpts:
        os.environ["JUMPMIX_CKPTS"] = a.ckpts
        globals()["CKPTS"] = sorted(ROOT.glob(a.ckpts))
    prm = pd.read_csv(ROOT / "outputs" / "parameters_dhj_main.csv")
    if a.limit:
        prm = prm.iloc[np.linspace(0, len(prm) - 1, a.limit).round().astype(int)]
    tag = (f"_limit{a.limit}" if a.limit else "") + (f"_{a.tag}" if a.tag else "")
    cache = OUT / "_cache" / f"days{tag}"                                # one file per day: a stopped run loses only the days in flight
    cache.mkdir(parents=True, exist_ok=True)
    jobs = [(i, row) for i, row in prm.iterrows() if not (cache / f"{i}.pkl").exists()]
    print(f"{len(prm) - len(jobs)} of {len(prm)} days cached, {len(jobs)} to do", flush=True)
    t0, n_done, stopped = time.perf_counter(), 0, False
    pool = None
    if a.workers > 1 and jobs:
        from multiprocessing import Pool
        pool = Pool(a.workers)
    try:
        for i, recs in (pool.imap_unordered(check_day, jobs) if pool else map(check_day, jobs)):
            pd.to_pickle(recs, cache / f"{i}.tmp")
            os.replace(cache / f"{i}.tmp", cache / f"{i}.pkl")
            n_done += 1
            el = time.perf_counter() - t0
            if n_done % 50 == 0 or n_done == len(jobs):
                print(f"{n_done} of {len(jobs)} days in {el / 60:.0f} min, about {el / n_done * (len(jobs) - n_done) / 60:.0f} min left", flush=True)
            if a.max_minutes and el > 60 * a.max_minutes and n_done < len(jobs):
                stopped = True
                break
    finally:
        if pool:
            pool.terminate()
    if stopped:
        print(f"stopped after {a.max_minutes:g} minutes with {len(jobs) - n_done} days left: run the same command again to continue", flush=True)
        return
    res = [pd.read_pickle(cache / f"{i}.pkl") for i in prm.index]
    df = pd.DataFrame([r for rr in res for r in rr], columns=["part", "date", "tau", "x", "otm", "err"])
    df["tau_days"] = (df.tau * 365).round().astype(int)
    per_day = df[df.otm >= FLOOR_RS1].groupby(["part", "date"]).err.max().unstack(0).add_prefix("max_err_")
    per_day.to_csv(OUT / f"per_day{tag}.csv")
    s = summarise(df)
    s.to_csv(OUT / f"summary{tag}.csv", index=False)
    pd.set_option("display.width", 200)
    print(s.to_string(index=False, float_format=lambda v: f"{v:.3g}"))


if __name__ == "__main__":
    main()
