"""Tests for dh2/pinn2/jumpmix.py (the jump model priced from a diffusion surrogate by Merton mixing).  Run:  python3 -m pytest tests/test_jumpmix.py -q

What they pin down:
  - lam = 0 gives the diffusion surrogate's own price, exactly
  - with the EXACT diffusion pricer plugged in, the mixing equals the exact jump-model price to 1e-4 volatility points for wide, narrow and big
    jumps from 4 days to 1.6 years, against the independent COS pricer and, near the money, against the project pricer (which the exact polish
    uses).  The check over all 2,430 fitted days is exp_jumpmix_check.py (results/pinn_jumpmix/)
  - the mixed price is differentiable in the jump parameters (autograd agrees with central differences)
  - the ensemble surrogate is the mean of its members
"""
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

torch.set_num_threads(2)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn.surrogate import EnsembleSurrogate, Surrogate  # noqa: E402
from dh2.pinn2 import jumpmix as JM  # noqa: E402

# theta = (kappa1, theta1, sigma1, rho1, kappa2, theta2, sigma2, rho2), v1, v2, lam, mu_j, delta_j
SETS = {
    "today": (np.array([0.0501, 0.141, 0.1095, -0.602, 4.252, 0.00674, 1.285, -0.382]), 0.00794, 0.00936, 0.0627, -0.0805, 0.206),
    "busy": (np.array([2.0, 0.08, 1.2, -0.9, 9.0, 0.05, 0.6, 0.3]), 0.05, 0.04, 2.5, -0.15, 0.08),
    "narrow": (np.array([0.8, 0.02, 0.4, -0.6, 6.0, 0.015, 1.8, -0.4]), 0.012, 0.01, 1.0, -0.05, 0.01),
    "bigjump": (np.array([0.3, 0.05, 0.3, -0.7, 3.0, 0.01, 1.0, -0.3]), 0.01, 0.008, 1.27, -0.12, 0.25),
}
IN_BOX = (np.array([0.8, 0.02, 0.4, -0.6, 6.0, 0.015, 1.8, -0.4]), 0.012, 0.01)      # inside the shipped surrogates' box


def iv_err(um, ue, x, tau, x_max=np.inf):
    t = np.full_like(x, tau)
    ivm = D.implied_vol_unit(np.maximum(D.exact_otm(um, x), 1e-14), x, t)
    ive = D.implied_vol_unit(np.maximum(D.exact_otm(ue, x), 1e-14), x, t)
    ok = (D.exact_otm(ue, x) > 2e-6) & (np.abs(x) <= x_max)          # Rs 0.05 on a 25,000 strike
    return 100.0 * np.abs(ivm - ive)[ok]


@pytest.fixture(scope="module")
def sur():
    return Surrogate.load(device="cpu")


def test_lambda_zero_is_the_diffusion_surrogate(sur):
    th, v1, v2 = IN_BOX
    x = np.linspace(-0.25, 0.25, 21)
    for tau in (5 / 365, 0.1, 0.5):
        um = JM.JumpMixSurrogate(sur).price_normalized(x, v1, v2, tau, th, 0.0, -0.08, 0.2)
        assert np.max(np.abs(um - sur.price_normalized(x, v1, v2, tau, th))) <= 1e-12


@pytest.mark.parametrize("name", list(SETS))
def test_exact_mixing_is_the_exact_jump_price(name):
    th, v1, v2, lam, mu, dl = SETS[name]
    mix = JM.JumpMixSurrogate(JM.ExactDiffusion("cos"))
    for tau in (4 / 365, 32 / 365, 0.74, 1.6):
        sw = np.sqrt(D.total_variance(th, v1, v2, tau))
        x = np.unique(np.r_[np.linspace(-max(0.3, 4 * sw), max(0.3, 4 * sw), 17), np.linspace(-0.3, 0.3, 13)])
        um, ue = mix.price_normalized(x, v1, v2, tau, th, lam, mu, dl), JM.exact_jump_call(th, v1, v2, tau, lam, mu, dl, x, backend="cos")
        quoted, wings = iv_err(um, ue, x, tau, x_max=0.3), iv_err(um, ue, x, tau)
        assert quoted.size and np.max(quoted) <= 1e-4, (name, tau, np.max(quoted))      # where quotes live (data: |ln K/F| <= 0.22)
        assert np.max(wings) <= 1e-3, (name, tau, np.max(wings))                         # out to 4 Black standard deviations


@pytest.mark.parametrize("name", ["today", "busy"])
def test_exact_mixing_matches_the_project_pricer_near_the_money(name):
    th, v1, v2, lam, mu, dl = SETS[name]
    mix = JM.JumpMixSurrogate(JM.ExactDiffusion("cos"))
    x = np.linspace(-0.22, 0.22, 15)
    for tau in (7 / 365, 0.25, 0.74):
        e = iv_err(mix.price_normalized(x, v1, v2, tau, th, lam, mu, dl), JM.exact_jump_call(th, v1, v2, tau, lam, mu, dl, x), x, tau)
        assert np.max(e) <= 1e-4, (name, tau, np.max(e))


def test_jump_derivatives_by_autograd(sur):
    th, v1, v2 = IN_BOX
    mix = JM.JumpMix(sur)
    x = torch.linspace(-0.2, 0.2, 9, dtype=torch.float64)
    n = len(x)
    f64 = lambda a: torch.full((n,), float(a), dtype=torch.float64)
    thn = torch.as_tensor(th, dtype=torch.float64).expand(n, 8)
    jp = torch.tensor([0.8, -0.07, 0.15], dtype=torch.float64, requires_grad=True)
    tau = f64(0.2)

    def price(p):
        return mix.price(x, f64(v1), f64(v2), tau, thn, p[0].expand(n), p[1].expand(n), p[2].expand(n))

    u = price(jp)
    g = torch.stack([torch.autograd.grad(u[i], jp, retain_graph=True)[0] for i in range(n)])
    with torch.no_grad():
        for j in range(3):
            h = 1e-3 * max(abs(float(jp[j])), 0.05)
            pp, pm = jp.detach().clone(), jp.detach().clone()
            pp[j] += h; pm[j] -= h
            fd = (price(pp) - price(pm)) / (2 * h)
            assert torch.max(torch.abs(g[:, j] - fd)) <= 2e-2 * torch.max(torch.abs(fd)) + 1e-9, j


def test_ensemble_is_the_mean_of_its_members():
    from dh2.pinn2.model2 import load_surrogate
    paths = [ROOT / "results" / "pinn2" / "checkpoints" / f"m1longema400k_hybrid_r3_s{s}.pt" for s in range(3)]
    if not all(p.exists() for p in paths):
        pytest.skip("v2 checkpoints not present")
    ens = EnsembleSurrogate.load(paths)
    th, v1, v2 = IN_BOX
    x = np.linspace(-0.2, 0.2, 11)
    members = [load_surrogate(p).price_normalized(x, v1, v2, 0.1, th) for p in paths]
    assert np.max(np.abs(ens.price_normalized(x, v1, v2, 0.1, th) - np.mean(members, 0))) <= 1e-7
    xt = torch.tensor(x, dtype=torch.float32, requires_grad=True)
    u = ens.price_normalized(xt, v1, v2, 0.1, th)
    (gx,) = torch.autograd.grad(u.sum(), xt)
    assert torch.isfinite(gx).all()
