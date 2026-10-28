"""The jump model (dhj: Double Heston + Merton jumps) priced from a DIFFUSION-only surrogate, exactly in the jump dimension ("Merton mixing").

The jumps are independent of the diffusion and compensated so the forward is unchanged (dh2/models.py).  Conditional on n jumps in [0, tau]
the log forward gets an extra normal(n mu, n delta^2) shift and the compensator drift -lam kbar tau.  So, for the normalised call
u = C/(K DF) at x = ln(F/K), with u_D the diffusion price:

    u_J(x) = sum_n p_n E[u_D(x - lam kbar tau + Y_n)],    Y_n ~ normal(n mu, n delta^2),   p_n = Poisson(n; lam tau),   kbar = e^{mu + delta^2/2} - 1

The surrogate is split as it is built, u_D = u_BS(., w) + c(.)  (dh2/pinn/model.py: Black at the model's expected total variance w, plus the
network's correction c = DHNet.correction).  Then
  - n = 0:  u_D(x - lam kbar tau), one surrogate evaluation per quote;
  - n >= 1, Black part, in closed form (Merton 1976):  E[u_BS(z + Y_n, w)] = u_BS(z + n mu + n delta^2 / 2, w + n delta^2);
  - n >= 1, correction part: c is evaluated ONCE per (parameter set, expiry) on a fixed grid of K nodes, z = sqrt(w) L sinh(a t) / sinh(a),
    t uniform in [-1, 1] (fine near the money, coarse in the wings, out to L Black standard deviations), and its piecewise-linear interpolant
    is integrated against each normal density in closed form.  This is accurate for narrow and wide jump sizes alike (a narrow density
    returns the interpolated value, a wide one the density-weighted integral) and needs K surrogate evaluations per (parameter set, expiry)
    instead of K per quote.  Outside +-L sqrt(w) the correction is taken as zero (the surrogates are trained to make it vanish there).
Poisson terms are added until the remaining probability is below `tail`.  The jump part is therefore exact: the network only has to know the
diffusion (whose PDE it was trained on), and the quadrature error is measured against the exact jump pricer by tests/test_jumpmix.py and
exp_jumpmix_check.py with the EXACT diffusion pricer plugged in (ExactDiffusion), which isolates the quadrature from the network.

Derivatives: everything is torch.  In the calibration's global stage (dh2.calib_pinn) the grid values c are held fixed when the Jacobian is
taken (an inexact Gauss-Newton Jacobian: the n >= 1 correction terms carry weight p_n and are a small part of the price); the residuals
themselves are exact for the surrogate, and the final polish uses the exact pricer with its exact Jacobian (dh2/pricegrad.py).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2 import models as M  # noqa: E402
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import model as MD  # noqa: E402

INV_SQRT_2PI = 1.0 / math.sqrt(2.0 * math.pi)


def poisson_terms(lt_max: float, tail: float = 1e-10, cap: int = 200) -> int:
    """Number of jump terms n = 1..N so that P(Poisson(lt_max) > N) < tail."""
    if lt_max <= 0.0:
        return 0
    from scipy.stats import poisson
    return int(min(cap, max(1, poisson.isf(tail, lt_max))))


class ExactDiffusion:
    """An exact diffusion pricer behind the surrogate interface (forward and correction, float64, no gradients).

    backend 'cos' (default): dh2/cos.py, the independent COS pricer with adaptive terms and truncation, accurate far from the money too;
    backend 'pricer': the project's Gil-Pelaez pricer (pricer/models.py), whose fixed 0.5 integration step aliases far from the money when the
    distribution is wide (results/pricer_validation/README.md), so it is the right reference only near the money.
    Rows that share (v1, v2, tau, theta) share one pricer call."""

    exact = True

    def __init__(self, backend: str = "cos"):
        self.backend = backend

    def _price(self, x, v1, v2, tau, th):
        x, v1, v2, tau = (np.asarray(a.detach().cpu(), float).reshape(-1) for a in (x, v1, v2, tau))
        th = np.asarray(th.detach().cpu(), float).reshape(-1, 8)
        keys = np.column_stack([v1, v2, tau, th])
        uniq, inv = np.unique(keys, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        out = np.empty(len(x))
        for g in range(len(uniq)):
            rows = np.flatnonzero(inv == g)
            k = uniq[g]
            if self.backend == "cos":
                from dh2 import cos as C
                out[rows] = C.normalized_price(x[rows], k[2], np.array(D.theta_to_pricer(k[3:], k[0], k[1])), kind="call")
            else:
                out[rows] = D.pricer_call(k[3:][None, :], [k[0]], [k[1]], [k[2]], x[rows][None, :])[0]
        return out

    def forward(self, x, v1, v2, tau, th):
        return torch.as_tensor(self._price(x, v1, v2, tau, th), dtype=torch.float64)

    def correction(self, x, v1, v2, tau, th):
        u = self._price(x, v1, v2, tau, th)
        xa = np.asarray(x.detach().cpu(), float).reshape(-1)
        w = D.total_variance(np.asarray(th.detach().cpu(), float).reshape(-1, 8), np.asarray(v1.detach().cpu(), float).reshape(-1),
                             np.asarray(v2.detach().cpu(), float).reshape(-1), np.asarray(tau.detach().cpu(), float).reshape(-1))
        return torch.as_tensor(u - D.bs_unit(xa, w), dtype=torch.float64)

    __call__ = forward


def exact_jump_call(theta, v1, v2, tau, lam, mu, delta, x, backend: str = "pricer") -> np.ndarray:
    """Exact normalised call of the jump model (the reference for the mixing): one parameter set, strikes x.
    backend 'pricer': the project pricer exactly as dh2.models.price calls it for 'dhj'; 'cos': dh2/cos.py with the same jump term."""
    x = np.atleast_1d(np.asarray(x, float))
    p = D.theta_to_pricer(theta, v1, v2)
    if backend == "cos":
        from dh2 import cos as C
        return C.normalized_price(x, float(tau), np.array(p), kind="call", jump=np.array([lam, mu, delta], float))
    K = np.exp(-x)
    log_cf = lambda u: (M.P._log_cf_factor(u, *p[0:5], tau) + M.P._log_cf_factor(u, *p[5:10], tau) + M._jump_log_cf(u, tau, lam, mu, delta))
    return np.atleast_1d(M.P._price_from_log_cf(log_cf, 1.0, K, float(tau), 0.0, 0.0, "call")) / K


class JumpMix:
    """Jump-model prices from a diffusion surrogate (any object whose .model has forward(x, v1, v2, tau, th) and correction(...), e.g. a
    dh2.pinn.surrogate.Surrogate or EnsembleSurrogate), or from ExactDiffusion().  All inputs and outputs are float64 torch tensors; the
    network itself runs in its own dtype."""

    def __init__(self, base, K: int = 257, L: float = 16.0, a: float = 3.0, tail: float = 1e-10):
        self.base = base
        self.net = base if getattr(base, "exact", False) else base.model
        self.exact = getattr(base, "exact", False)
        self.domain = getattr(base, "domain", None)
        t = np.linspace(-1.0, 1.0, K)
        self.nodes = torch.tensor(L * np.sinh(a * t) / np.sinh(a), dtype=torch.float64)       # in units of sqrt(w)
        self.tail = tail

    # ---- the diffusion pieces, in float64
    def _call_net(self, f, x, v1, v2, tau, th):
        if self.exact:
            return f(x, v1, v2, tau, th)
        dt = next(self.net.parameters()).dtype
        return f(x.to(dt), v1.to(dt), v2.to(dt), tau.to(dt), th.to(dt)).to(torch.float64)

    def diffusion(self, x, v1, v2, tau, th):
        return self._call_net(self.net.forward, x, v1, v2, tau, th)

    def grid(self, v1g, v2g, taug, thg):
        """Group parameters (G,) -> correction nodes z (G, K) and values c (G, K), without gradients."""
        with torch.no_grad():
            w = MD.total_variance(None, v1g, v2g, taug, thg)
            z = torch.sqrt(w.clamp_min(1e-12))[:, None] * self.nodes[None, :]
            G, K = z.shape
            rep = lambda q: q[:, None].expand(G, K).reshape(-1)
            c = self._call_net(self.net.correction, z.reshape(-1), rep(v1g), rep(v2g), rep(taug), thg[:, None, :].expand(G, K, 8).reshape(-1, 8))
        return z, c.reshape(G, K)

    def price(self, x, v1, v2, tau, th, lam, mu, delta, zg=None, cg=None, gq=None):
        """Normalised jump-model calls for Q rows.  x, v1, v2, tau, lam, mu, delta (Q,), th (Q, 8), float64 (may require grad).
        Grid: (zg, cg) of shape (G, K) and the group index gq (Q,) of every row; if omitted, every row is its own group."""
        if zg is None:
            zg, cg = self.grid(v1, v2, tau, th)
            gq = torch.arange(len(x))
        kb = torch.exp(mu + 0.5 * delta**2) - 1.0
        lt = lam * tau
        z0 = x - lt * kb
        u0 = self.diffusion(z0, v1, v2, tau, th)
        N = poisson_terms(float(lt.detach().max()), self.tail) if len(lt) else 0
        if N == 0:
            return u0
        w = MD.total_variance(None, v1, v2, tau, th)
        pn = torch.exp(-lt)
        out = pn * u0
        z, c = zg[gq], cg[gq]
        coef = _hermite(z, c)                                  # cubic pieces c_k + c'_k y + A y^2 + B y^3, y = z - z_k
        z0k = z[:, :-1]
        for n in range(1, N + 1):
            pn = pn * lt / n                                   # Poisson weights by recursion: no factorial overflow, differentiable at lam = 0
            m = z0 + n * mu
            s = math.sqrt(n) * delta
            black = MD.bs_unit(m + 0.5 * n * delta**2, w + n * delta**2)
            out = out + pn * (black + _gauss_integral(z, z0k, coef, m, s))
        return out


def _hermite(z, c):
    """Cubic Hermite pieces through the grid values (G, K), slopes from the three-point (parabola) formula, one-sided at the ends.
    Returns (c_k, c'_k, A_k, B_k) of shape (G, K-1) so that c(z) = c_k + c'_k y + A_k y^2 + B_k y^3 on [z_k, z_k+1], y = z - z_k."""
    h = (z[:, 1:] - z[:, :-1]).clamp_min(1e-300)
    dl = (c[:, 1:] - c[:, :-1]) / h
    mid = (dl[:, :-1] * h[:, 1:] + dl[:, 1:] * h[:, :-1]) / (h[:, :-1] + h[:, 1:])
    d = torch.cat([dl[:, :1], mid, dl[:, -1:]], 1)                       # slopes at the K nodes
    A = (3.0 * dl - 2.0 * d[:, :-1] - d[:, 1:]) / h
    B = (d[:, :-1] + d[:, 1:] - 2.0 * dl) / h**2
    return c[:, :-1], d[:, :-1], A, B


def _gauss_integral(z, z0k, coef, m, s):
    """Sum over the pieces of the integral of the cubic interpolant against the normal(m, s^2) density, in closed form.
    With a = (z - m)/s and M_j = integral of a^j phi(a) over a piece: M0 = Phi(b) - Phi(a) (from the upper tail when a > 0, to keep precision),
    M1 = phi(a) - phi(b), M2 = M0 + a phi(a) - b phi(b), M3 = (a^2 + 2) phi(a) - (b^2 + 2) phi(b)."""
    ck, dk, A, B = coef
    aa = (z - m[:, None]) / s[:, None]
    a0, a1 = aa[:, :-1], aa[:, 1:]
    up = 0.5 * (a0 + a1) > 0
    M0 = torch.where(up, MD.ndtr(-a0) - MD.ndtr(-a1), MD.ndtr(a1) - MD.ndtr(a0))
    p0, p1 = torch.exp(-0.5 * a0**2) * INV_SQRT_2PI, torch.exp(-0.5 * a1**2) * INV_SQRT_2PI
    M1 = p0 - p1
    M2 = M0 + a0 * p0 - a1 * p1
    M3 = (a0**2 + 2.0) * p0 - (a1**2 + 2.0) * p1
    sc = s[:, None]
    dd = m[:, None] - z0k
    E1 = sc * M1 + dd * M0
    E2 = sc**2 * M2 + 2.0 * sc * dd * M1 + dd**2 * M0
    E3 = sc**3 * M3 + 3.0 * sc**2 * dd * M2 + 3.0 * sc * dd**2 * M1 + dd**3 * M0
    return (ck * M0 + dk * E1 + A * E2 + B * E3).sum(1)


class JumpMixSurrogate:
    """The jump-model surrogate with the inference API of dh2.pinn.surrogate.Surrogate plus the three jump parameters.

        jm = JumpMixSurrogate(Surrogate.load(...))          # or EnsembleSurrogate.load([...]); JumpMixSurrogate(ExactDiffusion()) for checks
        u  = jm.price_normalized(x, v1, v2, tau, theta, lam, mu, delta)
        iv = jm.implied_vol(x, v1, v2, tau, theta, lam, mu, delta)

    The diffusion part must lie inside the base surrogate's box (in_domain); the jump parameters are exact and need no box."""

    def __init__(self, base, **kw):
        self.base = base
        self.mix = JumpMix(base, **kw)
        self.domain = getattr(base, "domain", None)
        self.device = getattr(base, "device", "cpu")

    @staticmethod
    def _t(a, n):
        t = torch.as_tensor(np.asarray(a, float) if not isinstance(a, torch.Tensor) else a, dtype=torch.float64)
        return t.reshape(-1).expand(n) if t.numel() == 1 else t.reshape(-1)

    def price_normalized(self, x, v1, v2, tau, theta, lam, mu, delta) -> np.ndarray:
        x = np.atleast_1d(np.asarray(x, float))
        n = len(x)
        th = torch.as_tensor(np.asarray(theta, float), dtype=torch.float64)
        th = th.reshape(1, 8).expand(n, 8) if th.ndim == 1 else th
        with torch.no_grad():
            u = self.mix.price(self._t(x, n), self._t(v1, n), self._t(v2, n), self._t(tau, n), th, self._t(lam, n), self._t(mu, n), self._t(delta, n))
        return u.numpy()

    def implied_vol(self, x, v1, v2, tau, theta, lam, mu, delta) -> np.ndarray:
        x = np.atleast_1d(np.asarray(x, float))
        tau_a = np.broadcast_to(np.asarray(tau, float), x.shape)
        u = self.price_normalized(x, v1, v2, tau, theta, lam, mu, delta)
        return D.implied_vol_unit(np.maximum(D.exact_otm(u, x), 1e-14), x, tau_a)

    def in_domain(self, x, v1, v2, tau, theta):
        return self.base.in_domain(x, v1, v2, tau, theta)
