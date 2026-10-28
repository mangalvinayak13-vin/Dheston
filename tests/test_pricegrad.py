"""Tests for dh2/pricegrad.py (exact prices and their analytic Jacobian).  Run from the repository root:  python3 -m pytest tests/test_pricegrad.py -q

What they pin down:
  - the prices are dh2.models.price (the project pricer, unchanged) to round-off, for dh and dhj, calls and puts, short and long expiries
  - the Jacobian is the derivative of those prices: it matches central finite differences of dh2.models.price for every parameter
  - the internal-vector Jacobian (kappa2 = kappa1 + dk) matches finite differences of dh2.calib.residual, also for dhjs (rate only)
  - ExactObjective.fun is dh2.calib.residual itself, and least_squares with the analytic Jacobian recovers a surface priced from known parameters
"""
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dh2 import calib, models as M, pricegrad as PG  # noqa: E402
from dh2.data import Surface, black_iv, black_vega  # noqa: E402

# pricer-order parameter vectors: a typical diffusion fit, the 2026-10-06 jump fit (today.json), and a stressed set near the bounds
X_DH = [np.array([0.012, 0.8, 0.02, 0.4, -0.6, 0.01, 6.0, 0.015, 1.8, -0.4]),
        np.array([0.0081, 1.158, 0.0151, 0.0942, -0.97, 0.011, 4.509, 0.0118, 1.99, -0.342])]
X_DHJ = [np.array([0.00794, 0.0501, 0.141, 0.1095, -0.602, 0.00936, 4.252, 0.00674, 1.285, -0.382, 0.0627, -0.0805, 0.206]),
         np.array([0.05, 2.0, 0.08, 1.2, -0.9, 0.04, 9.0, 0.05, 0.6, 0.3, 2.5, -0.15, 0.08])]


def surface(model: str, x, T_days=(4, 11, 32, 95, 270, 600), spot=24000.0, r=0.065) -> Surface:
    """OTM quotes of six expiries (4 days to 1.6 years) priced by the exact pricer from the pricer-order vector x."""
    T = np.array(T_days, float) / 365.0
    q = np.full(len(T), 0.011)
    F = spot * np.exp((r - q) * T)
    K, e = [], []
    for k in range(len(T)):
        w = 0.22 * min(1.0, np.sqrt(T[k] / 0.25) + 0.3)
        ks = np.round(F[k] * np.exp(np.linspace(-w, w, 15)) / 50.0) * 50.0
        K += list(ks); e += [k] * len(ks)
    K, e = np.array(K), np.array(e)
    is_call = K >= F[e]
    n = len(K)
    S0 = Surface(date(2025, 3, 20), spot, r, T, F, q, [date(2025, 3, 20)] * len(T), K, e, is_call, np.zeros(n), np.zeros(n), np.zeros(n),
                 np.ones(n), np.ones(n), "file")
    px = M.price(model, x, S0)
    iv = black_iv(np.maximum(px, 1e-9), F[e], K, T[e], r, is_call)
    iv = np.where(np.isfinite(iv), iv, 1e-3)
    return replace(S0, price=px, iv=iv, vega=black_vega(F[e], K, T[e], r, iv) / 100.0)


CASES = [("dh", x) for x in X_DH] + [("dhj", x) for x in X_DHJ]


@pytest.mark.parametrize("model,x", CASES)
def test_prices_are_the_project_pricer(model, x):
    S = surface(model, x)
    idx = np.arange(S.n)[::-1]                                  # any order: the result follows idx
    px, J = PG.price_and_jac(model, x, S, idx)
    assert J.shape == (S.n, len(x))
    ref = M.price(model, x, S, idx)
    assert np.max(np.abs(px - ref)) <= 1e-9 * S.spot           # rupees: round-off of the same integral


@pytest.mark.parametrize("model,x", CASES)
def test_jacobian_matches_central_differences(model, x):
    S = surface(model, x)
    _, J = PG.price_and_jac(model, x, S)
    lo, hi = (np.array(calib.BOUNDS["dhj"][i]) for i in (0, 1))
    width = (hi - lo)[: len(x)]
    width[6] = 15.0                                             # kappa2 in pricer order
    vw = 1.0 / np.maximum(S.vega, calib.VEGA_FLOOR)
    worst = 0.0
    scale = np.max(np.abs(J) * width[None, :] * vw[:, None])
    for j in range(len(x)):
        h = 1e-4 * width[j]                                     # smaller steps drown in the round-off of 4-day deep-OTM prices (fractions of a rupee)
        xp, xm = x.copy(), x.copy()
        xp[j] += h; xm[j] -= h
        fd = (M.price(model, xp, S) - M.price(model, xm, S)) / (2 * h)
        worst = max(worst, np.max(np.abs(J[:, j] - fd) * width[j] * vw))
    assert worst <= 1e-5 * scale, (worst, scale)               # implied-vol points per full parameter range


@pytest.mark.parametrize("model,x", [("dh", X_DH[0]), ("dhj", X_DHJ[0])])
def test_internal_jacobian_has_the_dk_chain_rule(model, x):
    S = surface(model, x)
    idx = M.thin(S, 14)
    u = calib.from_phys(model, x)
    r, Ju = PG.residual_and_jac(model, u, S, idx)
    assert np.allclose(r, calib.residual(model, u, S, idx), atol=1e-8)   # vol points: same integral, different summation order
    for j in (1, 6):                                            # kappa1 moves kappa2 too; dk moves only kappa2
        h = 1e-4 * (calib.BOUNDS[model][1][j] - calib.BOUNDS[model][0][j])
        up, um = u.copy(), u.copy()
        up[j] += h; um[j] -= h
        fd = (calib.residual(model, up, S, idx) - calib.residual(model, um, S, idx)) / (2 * h)
        assert np.max(np.abs(Ju[:, j] - fd)) <= 1e-5 * max(1.0, np.max(np.abs(fd)))


def test_dhjs_takes_the_rate_column_only():
    x = X_DHJ[0].copy()
    x[11], x[12] = calib.MU_J, calib.DELTA_J
    S = surface("dhj", x)
    idx = M.thin(S, 14)
    u = calib.from_phys("dhjs", x)
    assert len(u) == 11
    r, Ju = PG.residual_and_jac("dhjs", u, S, idx)
    assert Ju.shape == (len(idx), 11)
    h = 1e-4 * 8.0                                              # 1e-4 of the rate's bound width
    up, um = u.copy(), u.copy()
    up[10] += h; um[10] -= h
    fd = (calib.residual("dhjs", up, S, idx) - calib.residual("dhjs", um, S, idx)) / (2 * h)
    assert np.max(np.abs(Ju[:, 10] - fd)) <= 1e-5 * max(1.0, np.max(np.abs(fd)))


def test_least_squares_with_the_exact_jacobian_recovers_a_known_surface():
    x = X_DH[0]
    S = surface("dh", x)
    idx = M.thin(S, 14)
    obj = PG.ExactObjective("dh", S, idx)
    lo, hi = (np.array(b) for b in calib.BOUNDS["dh"])
    u0 = calib.clip("dh", calib.from_phys("dh", x) * np.array([1.3, 0.7, 1.2, 0.8, 0.9, 0.8, 1.2, 1.3, 0.9, 1.1]))
    fit = least_squares(obj.fun, u0, jac=obj.jac, bounds=(lo, hi), loss="soft_l1", f_scale=calib.F_SCALE,
                        x_scale=np.maximum(hi - lo, 1e-9) * 0.05, ftol=1e-12, xtol=1e-12, gtol=1e-12, max_nfev=400)
    err = M.iv_error("dh", calib.to_phys("dh", fit.x), S)
    assert np.sqrt(np.mean(err**2)) < 1e-3                     # vol points: the prices are recovered (parameters need not be)
    assert obj.n_jac >= 1 and obj.n_fun >= obj.n_jac
