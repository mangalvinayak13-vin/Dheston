"""Evaluation of a surrogate on the protocol metrics (results/pinn2/PROTOCOL.md).  Same sets, masks, formulas and seeds as dh2/pinn (validate.py, checks.py).
  iv_metrics   M1/M2: mean / 95th-percentile IV error on the development "mix" set and on the real held-out chains (and, exploratory, on the box set)
  greek_stats  M3: gamma error (fraction of Black gamma) on the 336 real held-out quotes of results/pinn/greeks_points.npz
  pde_stats    M3: normalised PDE residual (median, 95th, RMS) on a fixed random 6,000 scored real quotes
  arb_stats    M4: arbitrage violation shares at tolerance 1e-6 of the forward
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import checks as CK  # noqa: E402
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402


def iv_metrics(sur, sets: dict, names=("mix", "real")) -> dict:
    out = {}
    for nm in names:
        ref = sets[nm]
        u = V.predict_set(sur, ref)
        iv = D.implied_vol_unit(np.maximum(D.exact_otm(u, ref["x"]), 1e-14), ref["x"], ref["tau"])
        err = 100.0 * (iv - ref["iv"])
        m = V._mask(ref)
        s = V.summarize(err, m)
        out[nm] = {k: s[k] for k in ("mean", "median", "p95", "p99", "max", "n")}
    return out


def _greek_points(sets: dict):
    z = np.load(ROOT / "results" / "pinn" / "greeks_points.npz")
    idx = z["idx"]; real = sets["real"]
    return idx, z["exact"], z["g_bs"], z["v_bs"], real


def greek_stats(sur, sets: dict) -> dict:
    idx, ex, g_bs, v_bs, real = _greek_points(sets)
    x, tau, v1, v2, th = real["x"][idx], real["tau"][idx], real["v1"][idx], real["v2"][idx], real["theta"][idx]
    n = len(idx)
    g = sur.greeks(np.ones(n), np.exp(-x), tau, np.ones(n), th, v1, v2, S=1.0)
    ge = np.abs(g["gamma_S"] - ex[:, 1]) / g_bs
    de = np.abs(g["delta_S"] - ex[:, 0])
    v1e = np.abs(g["dC_dv1"] - ex[:, 2]) / v_bs
    return {"gamma_med": float(np.median(ge)), "gamma_p95": float(np.percentile(ge, 95)), "gamma_mean": float(ge.mean()),
            "delta_med": float(np.median(de)), "delta_p95": float(np.percentile(de, 95)),
            "vega1_med": float(np.median(v1e)), "vega1_p95": float(np.percentile(v1e, 95))}


def pde_stats(sur, sets: dict, n: int = 6000) -> dict:
    real = sets["real"]
    ok = np.flatnonzero(V._mask(real))
    pick = np.sort(np.random.default_rng(31).choice(ok, n, replace=False))
    sub = {k: real[k][pick] for k in ("x", "v1", "v2", "tau", "theta")}
    return V.residual_stats(sur, sub, n=n, floor=1e-4)


def arb_stats(sur, sets: dict, tol: float = 1e-6) -> dict:
    """Same grids and seed as dh2/pinn/checks.stage_arb (surrogate side only; the exact pricer has zero violations)."""
    dom = _DOM[0]
    rng = np.random.default_rng(21)
    th_b, a_b, b_b = D.sample_params(75, dom, rng, p_emp=0.0)
    real = sets["real"]
    days = rng.choice(np.unique(real["day"]), 75, replace=False)
    ii = np.array([np.flatnonzero(real["day"] == d)[0] for d in days])
    theta = np.vstack([th_b, real["theta"][ii]]); v1 = np.concatenate([a_b, real["v1"][ii]]); v2 = np.concatenate([b_b, real["v2"][ii]])
    xs = np.linspace(0.25, -0.25, 101)
    taus = np.array([5, 14, 30, 90, 180]) / 365.0
    K = np.exp(-xs)
    xk = np.log(1.0 / np.array([0.9, 0.95, 1.0, 1.05, 1.1]))
    tc = np.exp(np.linspace(np.log(5 / 365), np.log(0.6), 40))
    C = CK._curves(sur, theta, v1, v2, taus, xs, False)
    d1 = np.diff(C, axis=1)
    lam = (K[2:] - K[1:-1]) / (K[2:] - K[:-2])
    bf = lam * C[:, :-2] + (1 - lam) * C[:, 2:] - C[:, 1:-1]
    th2 = np.repeat(theta, len(tc), 0); a1 = np.repeat(v1, len(tc)); a2 = np.repeat(v2, len(tc)); t2 = np.tile(tc, len(theta))
    X = np.tile(xk, (len(t2), 1))
    u = sur.price_normalized(X.ravel(), np.repeat(a1, len(xk)), np.repeat(a2, len(xk)), np.repeat(t2, len(xk)), np.repeat(th2, len(xk), 0)).reshape(X.shape)
    Cc = (np.exp(-X) * u).reshape(len(theta), len(tc), len(xk))
    cal = np.diff(Cc, axis=1)
    return {"arb_convex": float((bf < -tol).mean()), "arb_monotone": float((d1 > tol).mean()), "arb_calendar": float((cal < -tol).mean()),
            "arb_worst_convex": float(max((-bf).max(), 0.0))}


_DOM = [None]


def set_domain(dom):
    _DOM[0] = dom
