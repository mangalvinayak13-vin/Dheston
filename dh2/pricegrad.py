"""Exact prices AND their exact derivatives with respect to the model parameters, for the Double Heston models (dh, dhj, dhjs).

Why: dh2.calib.fit_day and the exact polish of dh2.calib_pinn give scipy's least_squares a residual only, so its Jacobian is a 2-point finite
difference: one extra pricing of the surface per parameter, and a derivative with truncation error in the flat valleys where the fits end.
Here the Jacobian is the analytic derivative of the SAME discretised price the project pricer computes: the same characteristic function
(pricer/models.py::_log_cf_factor, the "little trap" form, plus dh2.models._jump_log_cf), the same Gil-Pelaez integral on the same grid
(pricer/models.py::_integration_grid, chosen by the same probes), the same intrinsic floor and the same put-call parity. The pricer itself is
not changed (project rule); only the derivative is new.

d log phi / d p is written out by the chain rule through c, d, g, e of the little-trap formula. The grid is held fixed (it is piecewise
constant in the parameters), and where the intrinsic floor binds the derivative is zero (the floored price does not move).
tests/test_pricegrad.py checks the prices against dh2.models.price and the Jacobian against central finite differences.
"""
from __future__ import annotations

import numpy as np

from . import calib, models as M
from .data import Surface

P = M.P          # the project pricer module, loaded once (unchanged) by dh2.models
JUMPS = ("dhj", "dhjs")


def _factor(z, v0, kappa, theta, xi, rho, T):
    """One variance factor: L = C + D v0 at the complex points z (pricer/models.py::_log_cf_factor, same xi floor), and dL/d(v0, kappa, theta,
    xi, rho)."""
    xi_floored = xi < 1e-3
    xi = max(xi, 1e-3)
    a = 1j * z + z**2
    c = kappa - rho * xi * 1j * z
    d = np.sqrt(c**2 + xi**2 * a)
    g = (c - d) / (c + d)
    e = np.exp(-d * T)
    one_ge, one_g = 1.0 - g * e, 1.0 - g
    B = (c - d) * T - 2.0 * np.log(one_ge / one_g)
    kt = kappa * theta / xi**2
    N, Q = (c - d) * (1.0 - e), xi**2 * one_ge
    D = N / Q

    def dL(dc, dxi, dkt):
        dd = (c * dc + xi * a * dxi) / d
        dg = 2.0 * (d * dc - c * dd) / (c + d) ** 2
        de = -T * e * dd
        dB = (dc - dd) * T - 2.0 * (dg / one_g - (dg * e + g * de) / one_ge)
        dN = (dc - dd) * (1.0 - e) - (c - d) * de
        dQ = 2.0 * xi * dxi * one_ge - xi**2 * (dg * e + g * de)
        return dkt * B + kt * dB + (dN * Q - N * dQ) / Q**2 * v0

    g_xi = np.zeros_like(c) if xi_floored else dL(-rho * 1j * z, 1.0, -2.0 * kappa * theta / xi**3)
    grads = [D, dL(np.ones_like(c), 0.0, theta / xi**2), (kappa / xi**2) * B, g_xi, dL(-xi * 1j * z, 0.0, 0.0)]
    return kt * B + D * v0, grads


def _jump(z, T, lam, mu, delta):
    """Merton jump term (dh2.models._jump_log_cf) and its derivatives in (lam, mu_j, delta_j)."""
    kb1 = np.exp(mu + 0.5 * delta**2)                    # 1 + kappa_bar
    E = np.exp(1j * z * mu - 0.5 * delta**2 * z**2)
    core = E - 1.0 - 1j * z * (kb1 - 1.0)
    return lam * T * core, [T * core, lam * T * 1j * z * (E - kb1), -lam * T * delta * (z**2 * E + 1j * z * kb1)]


def log_cf_and_grad(model: str, x, T: float, z):
    """log phi(z) of the model with the pricer's parameter vector x, and its gradient, shape (len(x), len(z))."""
    L1, g1 = _factor(z, *x[0:5], T)
    L2, g2 = _factor(z, *x[5:10], T)
    L, G = L1 + L2, g1 + g2
    if model in JUMPS:
        Lj, gj = _jump(z, T, *x[10:13])
        L, G = L + Lj, G + gj
    return L, np.array(G)


def _grid(model: str, x, T: float):
    """The integration grid the project pricer picks for these parameters (same log characteristic function, same probes)."""
    if model in JUMPS:
        f = lambda u: (P._log_cf_factor(u, *x[0:5], T) + P._log_cf_factor(u, *x[5:10], T) + M._jump_log_cf(u, T, *x[10:13]))
    else:
        f = lambda u: P._log_cf_factor(u, *x[0:5], T) + P._log_cf_factor(u, *x[5:10], T)
    return P._integration_grid(f)


def _probabilities(model: str, x, T: float, k):
    """Gil-Pelaez probabilities P1, P2 at log-strikes k = ln(K/F) and their parameter derivatives (len(k), len(x)), on the pricer's grid."""
    U, W = _grid(model, x, T)
    osc = np.exp(-1j * k[:, None] * U[None, :]) / (1j * U[None, :])
    L0, G0 = log_cf_and_grad(model, x, T, U)
    L1, G1 = log_cf_and_grad(model, x, T, U - 1j)
    phi, phis = np.exp(L0), np.exp(L1)
    P2 = 0.5 + np.real(osc @ (W * phi)) / np.pi
    P1 = 0.5 + np.real(osc @ (W * phis)) / np.pi
    dP2 = np.real(osc @ (W * phi * G0).T) / np.pi
    dP1 = np.real(osc @ (W * phis * G1).T) / np.pi
    return P1, P2, dP1, dP2


def call_and_jac(model: str, x, spot: float, K, T: float, r: float, q: float):
    """Call prices (rupees) at strikes K of one expiry and their derivatives d call / d x, shape (len(K), len(x)).
    Mirrors pricer/models.py::_price_from_log_cf line by line."""
    K = np.atleast_1d(np.asarray(K, float))
    F = spot * np.exp((r - q) * T)
    P1, P2, dP1, dP2 = _probabilities(model, x, T, np.log(K / F))
    df = np.exp(-r * T)
    call = df * (F * P1 - K * P2)
    dcall = df * (F * dP1 - K[:, None] * dP2)
    floor = np.maximum(df * (F - K), 0.0)
    floored = call < floor
    dcall[floored] = 0.0
    return np.where(floored, floor, call), dcall


def normalized_call_and_grads(model: str, x, xm, tau: float):
    """The surrogate's coordinates (F = 1, r = q = 0, K = e^-xm): u = C/K at log-moneyness xm = ln(F/K), with its EXACT derivatives
    u_x = du/dxm = u + P2 (since dC/dK = -P2) and du/d(pricer vector x), shape (len(xm), len(x)).  u equals dh2.pinn.data.pricer_call (same pricer,
    same grid) to round-off.  Where the intrinsic floor binds, u is the floor and only u_x of an in-the-money floor (e^xm) is non-zero.
    These are the 'differential' labels of the wide-box surrogate (dh2/pinn2/wide.py): exact, where results/pinn2 used finite differences."""
    xm = np.atleast_1d(np.asarray(xm, float))
    K = np.exp(-xm)
    P1, P2, dP1, dP2 = _probabilities(model, x, tau, -xm)
    call = P1 - K * P2
    floor = np.maximum(1.0 - K, 0.0)
    floored = call < floor
    u = np.where(floored, floor, call) / K
    ux = np.where(floored, np.where(xm > 0, np.exp(xm), 0.0), u + P2)
    J = (dP1 - K[:, None] * dP2) / K[:, None]
    J[floored] = 0.0
    return u, ux, J


def price_and_jac(model: str, x, S: Surface, idx: np.ndarray | None = None):
    """dh2.models.price of the quotes (all, or idx in that order) and its Jacobian in the pricer's parameter vector x (10 or 13 columns).
    Puts follow by put-call parity, whose parity term does not depend on the parameters."""
    if model not in ("dh",) + JUMPS:
        raise ValueError(model)
    x = np.asarray(x, float)
    sel = np.arange(S.n) if idx is None else np.asarray(idx)
    want = np.zeros(S.n, bool)
    want[sel] = True
    out, J = np.zeros(S.n), np.zeros((S.n, len(x)))
    for e, qi in M.groups(S):
        qi = qi[want[qi]]
        if not qi.size:
            continue
        T, F, r = S.T[e], S.F[e], S.r
        call, dcall = call_and_jac(model, x, S.spot, S.K[qi], T, r, S.q[e])
        out[qi] = np.where(S.is_call[qi], call, call - np.exp(-r * T) * (F - S.K[qi]))
        J[qi] = dcall
    return out[sel], J[sel]


def internal_jac(model: str, Jx: np.ndarray) -> np.ndarray:
    """Jacobian in the pricer's vector -> Jacobian in the calibrator's internal vector u (dh2.calib.to_phys: kappa2 = kappa1 + dk)."""
    Ju = Jx.copy()
    Ju[:, 1] = Jx[:, 1] + Jx[:, 6]
    return Ju[:, :11] if model == "dhjs" else Ju


def residual_and_jac(model: str, u, S: Surface, idx: np.ndarray):
    """dh2.calib.residual (implied-vol points) and its exact Jacobian in the internal vector u."""
    px, Jx = price_and_jac(model, calib.to_phys(model, u), S, idx)
    w = 1.0 / np.maximum(S.vega[idx], calib.VEGA_FLOOR)
    return (px - S.price[idx]) * w, internal_jac(model, Jx) * w[:, None]


class ExactObjective:
    """fun and jac for scipy.optimize.least_squares on the exact pricer. fun is dh2.calib.residual itself (so a fit's cost is the project's
    cost to the last bit); jac is the analytic Jacobian. Counts surface pricings: n_fun residual calls, n_jac Jacobian calls."""

    def __init__(self, model: str, S: Surface, idx: np.ndarray):
        self.model, self.S, self.idx = model, S, np.asarray(idx)
        self.n_fun = self.n_jac = 0

    def fun(self, u):
        self.n_fun += 1
        return calib.residual(self.model, np.asarray(u, float), self.S, self.idx)

    def jac(self, u):
        self.n_jac += 1
        return residual_and_jac(self.model, np.asarray(u, float), self.S, self.idx)[1]
