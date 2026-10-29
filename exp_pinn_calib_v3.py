"""Quality-first PINN-accelerated calibration of the diffusion (dh) and jump (dhj) Double Heston models.  Protocol: results/pinn_calib_v3/PROTOCOL.md.

    python3 exp_pinn_calib_v3.py reference --model dh|dhj   # the reference optimum of every design and test day (the yardstick)
    python3 exp_pinn_calib_v3.py design    --model dh|dhj   # DEVELOPMENT days only: choose the surrogate and the configuration by the quality rule, freeze
    python3 exp_pinn_calib_v3.py test      --model dh|dhj   # the 118 paired test days: the frozen method and two exact baselines, once
    python3 exp_pinn_calib_v3.py report    --model dh|dhj   # tables and headline.json from the caches (nothing is recomputed)
    add --synthetic: synthetic surfaces (exact JUMP-model prices at each day's fitted parameters plus 0.3 vol point noise, on NIFTY-like
    layouts with the day's own numbers of quotes and expiries) instead of the NSE data, written to results/pinn_calib_v3_synthetic/: the
    container check of the pipeline and the synthetic study (dhj well specified, dh misspecified as on the real data).
    PINNCAL3_NDAYS=k limits every day list to k days (smoke runs).
    --workers N (or PINNCAL3_WORKERS=N) runs N days at a time, one per core, in the reference, design and test stages.  Results are the same;
    the per-day times in the tables are then measured with the cores busy, so compare times only within one run.

What is scored (every number with the EXACT pricer; the surrogate never appears in a metric):
  cost ratio   log(cost / reference cost) per day, where the reference is the best exact cost found by the reference stage or by ANY method on that
               day (so every ratio is >= 0; how often a method beat the reference stage is reported).  Primary metric: its mean.
  shares       days within 0.1% and within 1% of the reference; the worst day.
  rmse         same-day implied-vol RMSE over every quote, and its paired difference with the reference solution.
  time         wall time and exact-pricer evaluations, reported last and never used to choose.
Selection rule (design stage, development days only): the lowest mean log cost ratio; candidates within 0.0005 of it are tied and the tie is
broken by the worst day (also to within 0.0005), then by the mean time.  Methods on test days: 'accel' (the frozen accelerated fit), 'exact4_fd' (dh2.calib.fit_day,
the published recipe: 4 starts, finite differences, 120 evaluations) and 'exact4_conv' (the same starts with the analytic Jacobian, run to
convergence: the quality-matched exact competitor).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import json
import pickle
import sys
import time
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import torch

torch.set_num_threads(int(os.environ.get("PINNCAL3_THREADS", "2")))
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dh2 import calib, calib_pinn as CP, models as M          # noqa: E402
from dh2.data import Surface, black_iv, black_vega            # noqa: E402

SPLIT = date(2022, 1, 1)
CK = ROOT / "results" / "pinn2" / "checkpoints"
SURROGATES = {                                                # the ensembles results/pinn2 found most accurate (3-seed / 5-seed, 400k steps)
    "hyb400x3": [CK / f"m1longema400k_hybrid_r3_s{s}.pt" for s in range(3)],
    "dann400x5": [CK / f"m1long400k_dann_r3_s{s}.pt" for s in range(5)],
}
WIDE = ROOT / "results" / "pinn_wide" / "checkpoints"          # Step 4 of the plan: the wide-box ensemble, used when present
if WIDE.exists() and list(WIDE.glob("*.pt")):
    SURROGATES["wide"] = sorted(WIDE.glob("*.pt"))
DESIGN_GRID = {                                               # quality-first variants (all: rerank, box guard, day seeds, converged exact-Jacobian polish)
    "dh": {f"Q{n}_p{k}": replace(CP.QUALITY, n_starts=n, keep=(n // 4, 8), n_polish=k) for n in (64, 128, 256) for k in (2, 4)},
    "dhj": {f"Q{n}_p{k}": replace(CP.QUALITY_J, n_starts=n, keep=(max(8, n // 4), 8), n_polish=k) for n in (32, 64, 128) for k in (2, 4)},
}
TIE = 0.0005
TARGETS = {"mean_log_ratio_max": 0.001, "share_within_0.1pct_min": 0.95, "worst_ratio_max": 0.01}
NDAYS = int(os.environ.get("PINNCAL3_NDAYS", "0"))
if os.environ.get("PINNCAL3_SMOKE"):                          # smoke runs: one small configuration, one surrogate, short reference
    DESIGN_GRID = {m: {k: replace(v, n_starts=16, keep=(8, 4))} for m, g in DESIGN_GRID.items() for k, v in [next(iter(g.items()))]}
    SURROGATES = {"hyb400x3": SURROGATES["hyb400x3"]}
if os.environ.get("PINNCAL3_GRID"):                           # a subset of the design grid by name (smaller studies; the protocol's grid is the default)
    _keep = os.environ["PINNCAL3_GRID"].split(",")
    DESIGN_GRID = {m: {k: v for k, v in g.items() if k in _keep} for m, g in DESIGN_GRID.items()}
if os.environ.get("PINNCAL3_SURR"):                           # a subset of the surrogates by name
    SURROGATES = {k: v for k, v in SURROGATES.items() if k in os.environ["PINNCAL3_SURR"].split(",")}


# ------------------------------------------------------------------ worlds
def out_dir(synthetic: bool) -> Path:
    return ROOT / "results" / ("pinn_calib_v3_synthetic" if synthetic else "pinn_calib_v3")


def real_world():
    from dh2.data import load_all
    S = load_all()
    dev = [s for s in S if s.day < SPLIT][::25]
    test = [s for s in S if s.day >= SPLIT][::10]
    return dev, test


def _synthetic_surface(model: str, x, day: date, n_exp: int, n_quotes: int, rng: np.random.Generator, noise: float = 0.3) -> Surface:
    """Exact prices of the pricer-order vector x on a NIFTY-like chain (weekly, monthly, quarterly, half-year and yearly expiries; OTM strikes on a
    50-point grid within |ln K/F| <= 0.22; prices of at least Rs 1), plus iid implied-vol noise of `noise` points (closing prints)."""
    spot, r = 22000.0, 0.065
    ladder = np.array([3 + day.toordinal() % 5, 0, 0, 0, 63, 91, 182, 365, 730], float)
    ladder[1:4] = ladder[0] + np.array([7, 14, 28])
    T = np.sort(ladder[:max(2, min(n_exp, len(ladder)))]) / 365.0
    q = np.full(len(T), 0.012)
    F = spot * np.exp((r - q) * T)
    per = max(6, int(round(n_quotes / len(T))))
    K, e = [], []
    for k in range(len(T)):
        ks = np.unique(np.round(F[k] * np.exp(np.linspace(-0.22, 0.22, 4 * per)) / 50.0) * 50.0)
        ks = ks[np.unique(np.round(np.linspace(0, len(ks) - 1, min(per, len(ks)))).astype(int))]
        K += list(ks); e += [k] * len(ks)
    K, e = np.array(K), np.array(e)
    is_call = K >= F[e]
    n = len(K)
    S0 = Surface(day, spot, r, T, F, q, [day] * len(T), K, e, is_call, np.zeros(n), np.zeros(n), np.zeros(n), np.ones(n), np.ones(n), "synthetic")
    px = M.price(model, x, S0)
    keep = px >= 1.0
    iv = black_iv(px, F[e], K, T[e], r, is_call)
    keep &= np.isfinite(iv)
    iv = iv + rng.normal(0.0, noise / 100.0, n)
    iv = np.maximum(iv, 0.01)
    from dh2.data import black_price
    px_noisy = black_price(F[e], K, T[e], r, iv, is_call)
    sel = np.flatnonzero(keep)
    S = Surface(day, spot, r, T, F, q, [day] * len(T), K[sel], e[sel], is_call[sel], px_noisy[sel], iv[sel],
                black_vega(F[e[sel]], K[sel], T[e[sel]], r, iv[sel]) / 100.0, np.ones(len(sel)), np.ones(len(sel)), "synthetic")
    S.truth = np.asarray(x, float)
    return S


def synthetic_world(model: str):
    """Design days: 52 development days (every 25th) of the jump-model fits; test days: the 118 paired test days (results/pinn_calib_hybrid400).
    The 'market' of every day is the JUMP model at that day's fitted parameters (outputs/parameters_dhj_main.csv) plus noise, on the day's own
    number of quotes and expiries.  So the jump-model calibration is well specified, and the diffusion calibration is misspecified as it is on
    the real data (where xi2 sits on its bound on 91% of days, results/identifiability): both are scored against their own reference optimum."""
    jm = pd.read_csv(ROOT / "outputs" / "parameters_dhj_main.csv", parse_dates=["date"])
    jm["day"] = jm.date.dt.date
    per = pd.read_csv(ROOT / "results" / "pinn_calib_hybrid400" / "per_day.csv", parse_dates=["day"])
    test_days = [d.date() for d in per.day]
    dev_days = [d for d in jm.day if d < SPLIT][::25][:52]
    lay = {d.date(): (int(ne), int(nq)) for d, ne, nq in zip(per.day, per.n_expiries, per.n_quotes)}
    cols = ["v0_slow", "kappa_slow", "theta_slow", "xi_slow", "rho_slow", "v0_fast", "kappa_fast", "theta_fast", "xi_fast", "rho_fast", "jump_rate",
            "jump_mean", "jump_sd"]
    truth = {d: row[cols].to_numpy(float) for d, (_, row) in zip(jm.day, jm.iterrows())}

    def build(days):
        out = []
        for d in days:
            if d not in truth:
                continue
            ne, nq = lay.get(d, (7, 300))
            out.append(_synthetic_surface("dhj", truth[d], d, ne, nq, np.random.default_rng(d.toordinal())))
        return out
    return build(dev_days), build(test_days)


def world(model: str, synthetic: bool):
    dev, test = synthetic_world(model) if synthetic else real_world()
    assert all(s.day < SPLIT for s in dev) and all(s.day >= SPLIT for s in test)
    if NDAYS:
        dev, test = dev[:NDAYS], test[:NDAYS]
    return dev, test


# ------------------------------------------------------------------ helpers
def load_cache(path: Path) -> dict:
    return pickle.load(open(path, "rb")) if path.exists() else {}


def save_cache(obj: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f)
    tmp.replace(path)


WORKERS = int(os.environ.get("PINNCAL3_WORKERS", "1"))        # --workers N: that many days at a time, one per core (the parent alone writes the caches)
_SUR: dict = {}


def _init_worker() -> None:
    torch.set_num_threads(1)


def run_jobs(fn, jobs, workers: int):
    """fn(job) for every job, yielded as each finishes; with workers > 1 in separate processes (completion order)."""
    jobs = list(jobs)
    if workers <= 1 or len(jobs) <= 1:
        for j in jobs:
            yield fn(j)
        return
    from multiprocessing import Pool
    with Pool(min(workers, len(jobs)), initializer=_init_worker) as pool:
        yield from pool.imap_unordered(fn, jobs)


def _surrogate(name: str, model: str):                         # one load per process
    if (name, model) not in _SUR:
        _SUR[(name, model)] = load_surrogate(name, model)
    return _SUR[(name, model)]


def load_surrogate(name: str, model: str):
    from dh2.pinn.surrogate import EnsembleSurrogate
    from dh2.pinn2.jumpmix import JumpMixSurrogate
    ens = EnsembleSurrogate.load(SURROGATES[name])
    return JumpMixSurrogate(ens) if model == "dhj" else ens


def cached_solutions(model: str, day: date) -> list:
    """Every cached solution of earlier runs for this day (dh test days only): extra starts for the reference."""
    if model != "dh":
        return []
    out = []
    for f in sorted((ROOT / "results").glob("pinn_calib*/params_*.csv")):
        if "pinn_calib_v3" in str(f):
            continue
        t = pd.read_csv(f)
        row = t[t.day == str(day)]
        if len(row):
            out.append(row.iloc[0][CP.NAMES].to_numpy(float))
    return out


def fit_record(fn, S, model) -> dict:
    t0, c0 = time.perf_counter(), time.process_time()
    f = fn()
    sc = CP.score(f["u"], S, M.thin(S, 14), model)
    return {"u": np.asarray(f["u"], float), "cost": sc["cost"], "rmse": sc["rmse"], "sec": time.perf_counter() - t0, "cpu": time.process_time() - c0,
            "n_exact": int(f.get("n_exact_calls", 0)), "n_jac": int(f.get("n_exact_jac", 0)), "box_limited": bool(f.get("box_limited", False)),
            "best_from": f.get("best_from", "exact"), "cost_sur": float(f.get("cost_surrogate_cands", np.nan)),
            "cost_extra": float(f.get("cost_extra_cands", np.nan))}


# ------------------------------------------------------------------ stages
def _reference_job(job):
    S, model, synthetic = job
    extra = [calib.from_phys("dhj", S.truth)] if (synthetic and model == "dhj") else ([] if synthetic else cached_solutions(model, S.day))
    r = CP.fit_day_reference(S, model, extra_starts=extra, n_sobol=32, seed=S.day.toordinal() % (2**31 - 1))
    sc = CP.score(r["u"], S, M.thin(S, 14), model)
    return str(S.day), {"u": r["u"], "cost": r["cost"], "rmse": sc["rmse"], "n_starts": r["n_starts"], "sec": r["t_total"],
                        "costs": np.array([q["cost"] for q in r["runs"]])}


def reference(model: str, synthetic: bool, workers: int = 1) -> None:
    out = out_dir(synthetic)
    path = out / "_cache" / f"reference_{model}.pkl"
    res = load_cache(path)
    dev, test = world(model, synthetic)
    for key, rec in run_jobs(_reference_job, [(S, model, synthetic) for S in dev + test if str(S.day) not in res], workers):
        res[key] = rec
        save_cache(res, path)
        print(f"reference {model} {key}: cost {rec['cost']:.6g} rmse {rec['rmse']:.4f} ({rec['sec']:.0f}s)", flush=True)


def _design_job(job):
    name, cname, cfg, S, model = job
    sur = _surrogate(name, model)
    return (name, cname, str(S.day)), fit_record(lambda: CP.fit_day_pinn(sur, S, cfg), S, model)


def design(model: str, synthetic: bool, workers: int = 1) -> None:
    out = out_dir(synthetic)
    ref = load_cache(out / "_cache" / f"reference_{model}.pkl")
    dev, _ = world(model, synthetic)
    missing = [str(S.day) for S in dev if str(S.day) not in ref]
    if missing:
        raise SystemExit(f"run the reference stage first ({len(missing)} design days have no reference)")
    path = out / "_cache" / f"design_{model}.pkl"
    res = load_cache(path)
    jobs = [(name, cname, cfg, S, model) for name in SURROGATES for cname, cfg in DESIGN_GRID[model].items() for S in dev
            if (name, cname, str(S.day)) not in res]
    for key, rec in run_jobs(_design_job, jobs, workers):
        res[key] = rec
        save_cache(res, path)
        if all((key[0], key[1], str(S.day)) in res for S in dev):
            print(f"design {model} {key[0]} {key[1]}: done", flush=True)
    rows = []
    for (name, cname, day), r in res.items():
        rc = min(ref[day]["cost"], min(v["cost"] for k, v in res.items() if k[2] == day))
        rows.append({"surrogate": name, "config": cname, "day": day, "log_ratio": np.log(max(r["cost"], 1e-300) / max(rc, 1e-300)), "sec": r["sec"]})
    d = pd.DataFrame(rows)
    g = d.groupby(["surrogate", "config"]).agg(mean_log_ratio=("log_ratio", "mean"), worst=("log_ratio", "max"),
                                               within_0p1=("log_ratio", lambda v: float(np.mean(v <= np.log(1.001)))), mean_sec=("sec", "mean"),
                                               n_days=("day", "nunique")).reset_index()
    best = g.mean_log_ratio.min()
    tied = g[g.mean_log_ratio <= best + TIE]
    tied = tied[tied.worst <= tied.worst.min() + TIE].sort_values("mean_sec")     # worst days within TIE are tied too, so rounding never decides
    pick = tied.iloc[0]
    g.to_csv(out / f"design_{model}.csv", index=False)
    cfg = DESIGN_GRID[model][pick.config]
    frozen = {"model": model, "surrogate": pick.surrogate, "checkpoints": [str(p.relative_to(ROOT)) for p in SURROGATES[pick.surrogate]],
              "config_name": pick.config, "config": asdict(cfg), "design_days": sorted({S.day.isoformat() for S in dev}),
              "rule": f"lowest mean log(cost/reference) on development days; within {TIE} tied, broken by the worst day (within {TIE} tied), then the mean time",
              "design_table": f"design_{model}.csv", "synthetic": synthetic}
    (out / f"frozen_config_{model}.json").write_text(json.dumps(frozen, indent=1, default=str))
    print(g.to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    print("frozen:", pick.surrogate, pick.config)


def load_frozen(model: str, synthetic: bool):
    f = out_dir(synthetic) / f"frozen_config_{model}.json"
    if not f.exists():
        raise SystemExit(f"{f} is missing: run the design stage first (the test stage never chooses anything)")
    fr = json.loads(f.read_text())
    c = dict(fr["config"])
    c["iters"], c["keep"] = tuple(c["iters"]), tuple(c["keep"])
    return fr, CP.PinnConfig(**c)


def _test_job(job):
    S, model, name, cfg, choice, prev = job
    sur = _surrogate(name, model)
    rec = prev or {"exact4_fd": fit_record(lambda: CP.fit_day_exact(S, model=model), S, model),
                   "exact4_conv": fit_record(lambda: CP.fit_day_exact(S, model=model, jac="exact", tol=1e-12, max_nfev=2000), S, model),
                   "n": S.n, "n_exp": len(S.T)}
    rec["accel"] = fit_record(lambda: CP.fit_day_pinn(sur, S, cfg), S, model)    # redone whenever the frozen choice changes; the exact fits are kept
    rec["frozen"] = choice
    return str(S.day), rec


def test(model: str, synthetic: bool, workers: int = 1) -> None:
    out = out_dir(synthetic)
    fr, cfg = load_frozen(model, synthetic)
    _, days = world(model, synthetic)
    path = out / "_cache" / f"test_{model}.pkl"
    res = load_cache(path)
    choice = [fr["surrogate"], fr["config_name"]]
    jobs = [(S, model, fr["surrogate"], cfg, choice, res.get(str(S.day))) for S in days
            if not (str(S.day) in res and res[str(S.day)].get("frozen") == choice)]
    for key, rec in run_jobs(_test_job, jobs, workers):
        res[key] = rec
        save_cache(res, path)
        print(f"test {model} {key}: " + "  ".join(f"{m} {rec[m]['cost']:.5g} ({rec[m]['sec']:.0f}s)" for m in ("accel", "exact4_fd", "exact4_conv")), flush=True)


def _boot(v, n=10000, seed=0):
    v = np.asarray(v, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(v, (n, len(v))).mean(1)
    return float(np.mean(v)), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def report(model: str, synthetic: bool) -> None:
    out = out_dir(synthetic)
    ref = load_cache(out / "_cache" / f"reference_{model}.pkl")
    res = load_cache(out / "_cache" / f"test_{model}.pkl")
    if not res:
        raise SystemExit("no test results")
    fr, _ = load_frozen(model, synthetic)
    if any(r.get("frozen") != [fr["surrogate"], fr["config_name"]] for r in res.values()):
        raise SystemExit("some test results come from another frozen choice: run the test stage again")
    sur = load_surrogate(fr["surrogate"], model)                        # only its box is used: is the best solution where the network was trained?
    methods = ("accel", "exact4_fd", "exact4_conv")
    rows = []
    for day, rec in sorted(res.items()):
        rc_stage = ref[day]["cost"] if day in ref else np.inf
        rc = min([rc_stage] + [rec[m]["cost"] for m in methods])
        u_best = min(([(ref[day]["cost"], ref[day]["u"])] if day in ref else []) + [(rec[m]["cost"], rec[m]["u"]) for m in methods], key=lambda c: c[0])[1]
        row = {"day": day, "n_quotes": rec["n"], "n_expiries": rec["n_exp"], "ref_cost": rc, "ref_stage_cost": rc_stage,
               "ref_rmse": ref[day]["rmse"] if day in ref else np.nan}
        for m in methods:
            row.update({f"cost_{m}": rec[m]["cost"], f"log_ratio_{m}": np.log(max(rec[m]["cost"], 1e-300) / max(rc, 1e-300)), f"rmse_{m}": rec[m]["rmse"],
                        f"sec_{m}": rec[m]["sec"], f"beat_ref_stage_{m}": bool(rec[m]["cost"] < rc_stage * (1 - 1e-9))})
        row["box_limited_accel"] = rec["accel"]["box_limited"]
        row["best_from_accel"] = rec["accel"].get("best_from", "")
        cs, ce = rec["accel"].get("cost_sur", np.nan), rec["accel"].get("cost_extra", np.nan)     # diagnostic: the surrogate candidates without the exact starts
        row["log_ratio_accel_surrogate_alone"] = row["log_ratio_accel"] + np.log(cs / np.fmin(cs, ce)) if np.isfinite(cs) else np.nan
        row["best_in_box"] = bool(CP.in_box(np.asarray(u_best, float), sur)[0])
        rows.append(row)
    d = pd.DataFrame(rows)
    d.to_csv(out / f"per_day_{model}.csv", index=False)
    q = []
    for m in methods:
        lr = d[f"log_ratio_{m}"].to_numpy()
        mean, lo, hi = _boot(lr)
        dr = (d[f"rmse_{m}"] - d.ref_rmse).to_numpy()
        q.append({"method": m, "n_days": len(d), "mean_log_ratio": mean, "ci_lo": lo, "ci_hi": hi, "median_log_ratio": float(np.median(lr)),
                  "share_within_0.1pct": float(np.mean(lr <= np.log(1.001))), "share_within_1pct": float(np.mean(lr <= np.log(1.01))),
                  "worst_log_ratio": float(lr.max()), "mean_rmse": float(d[f"rmse_{m}"].mean()), "mean_rmse_minus_ref": float(np.nanmean(dr)),
                  "days_beating_reference_stage": int(d[f"beat_ref_stage_{m}"].sum()), "mean_sec": float(d[f"sec_{m}"].mean())})
    qt = pd.DataFrame(q)
    qt["share_best_from_surrogate"] = np.where(qt.method == "accel", float(np.mean(d.best_from_accel == "surrogate")), np.nan)
    qt["share_box_limited"] = np.where(qt.method == "accel", float(np.mean(d.box_limited_accel)), np.nan)
    sa = d.log_ratio_accel_surrogate_alone.dropna().to_numpy()
    for k, v in (("mean_log_ratio_surrogate_alone", np.mean(sa) if len(sa) else np.nan),
                 ("share_surrogate_alone_within_0.1pct", np.mean(sa <= np.log(1.001)) if len(sa) else np.nan),
                 ("share_surrogate_alone_within_1pct", np.mean(sa <= np.log(1.01)) if len(sa) else np.nan)):
        qt[k] = np.where(qt.method == "accel", float(v), np.nan)
    qt["share_best_outside_box"] = np.where(qt.method == "accel", float(1.0 - np.mean(d.best_in_box)), np.nan)
    qt.to_csv(out / f"quality_{model}.csv", index=False)
    # exploratory, never used to choose: a plain exact fit with k random starts, read for free from the reference stage's own runs (its first 32
    # starts are day-seeded Sobol starts over the whole bounds, each polished to convergence); time estimated from its mean time per start
    al = [day for day in d.day if day in ref and len(ref[day]["costs"]) == ref[day]["n_starts"]]     # a failed start would shift the order
    rcd = d.set_index("day").ref_cost
    ms = []
    for k in ((4, 8, 12, 16, 32) if al else ()):
        lr = np.array([np.log(max(ref[day]["costs"][:k].min(), 1e-300) / max(rcd[day], 1e-300)) for day in al])
        ms.append({"n_sobol_starts": k, "n_days": len(al), "mean_log_ratio": float(lr.mean()), "share_within_0.1pct": float(np.mean(lr <= np.log(1.001))),
                   "share_within_1pct": float(np.mean(lr <= np.log(1.01))), "worst_log_ratio": float(lr.max()),
                   "est_sec": k * float(np.mean([ref[day]["sec"] / ref[day]["n_starts"] for day in al]))})
    pd.DataFrame(ms).to_csv(out / f"multistart_{model}.csv", index=False)
    a = qt[qt.method == "accel"].iloc[0]
    verdict = {"mean_log_ratio": bool(a.mean_log_ratio <= TARGETS["mean_log_ratio_max"]),
               "share_within_0.1pct": bool(a["share_within_0.1pct"] >= TARGETS["share_within_0.1pct_min"]),
               "worst_day": bool(a.worst_log_ratio <= np.log(1 + TARGETS["worst_ratio_max"]))}
    h = {"model": model, "synthetic": synthetic, "targets": TARGETS, "pass": verdict, "quality": q, "exploratory_exact_multistart": ms,
         "frozen": json.loads((out / f"frozen_config_{model}.json").read_text()) if (out / f"frozen_config_{model}.json").exists() else None}
    (out / f"headline_{model}.json").write_text(json.dumps(h, indent=1, default=float))
    pd.set_option("display.width", 220)
    print(qt.to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    if ms:
        print("exploratory, plain exact multi-start from the reference stage's runs:")
        print(pd.DataFrame(ms).to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    print("pre-registered targets met:", verdict)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["reference", "design", "test", "report"])
    ap.add_argument("--model", choices=["dh", "dhj"], default="dh")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--workers", type=int, default=WORKERS, help="days run at a time, one per core (reference, design and test stages); default PINNCAL3_WORKERS or 1")
    a = ap.parse_args()
    if a.stage == "report":
        report(a.model, a.synthetic)
    else:
        {"reference": reference, "design": design, "test": test}[a.stage](a.model, a.synthetic, a.workers)
