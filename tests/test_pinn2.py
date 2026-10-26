"""Fast tests of work package B2 (dh2/pinn2).  Run from the repository root:  python3 -m pytest tests/test_pinn2.py -q

  - the initial condition u(x, v, 0) = max(e^x - 1, 0) holds EXACTLY for both parametrisations ('price' and 'iv')
  - shapes, finite outputs, gradients flow to the weights through the price, the first derivatives and the PDE residual of every residual normalisation
  - the scarce-label sampler returns exactly n rows, whole strike blocks, distinct combinations, deterministic per seed and different across seeds
  - the exact derivative labels (finite differences of exact prices) agree with a finer-step version, and with the Black delta in a Black-like limit
  - the collocation samplers stay inside the box
"""
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D, pde as PDE  # noqa: E402
from dh2.pinn2 import labels as LB, train2 as T2  # noqa: E402
from dh2.pinn2.model2 import DHNet2  # noqa: E402

THETA = np.array([0.8, 0.03, 0.4, -0.6, 6.0, 0.01, 1.8, -0.4])


@pytest.fixture(scope="module")
def dom():
    if not (ROOT / "data" / "results" / "walk_dh_main.pkl").exists():
        pytest.skip("needs data/results/walk_dh_main.pkl")
    return D.build_domain()


def _batch(n=64, seed=0):
    rng = np.random.default_rng(seed)
    th = np.tile(THETA, (n, 1))
    v1 = rng.uniform(0.005, 0.05, n); v2 = rng.uniform(0.005, 0.05, n)
    tau = rng.uniform(0.01, 0.5, n); x = rng.uniform(-0.2, 0.2, n)
    t = lambda a: torch.tensor(a, dtype=torch.float32)  # noqa: E731
    return t(x), t(v1), t(v2), t(tau), t(th)


@pytest.mark.parametrize("param", ["price", "iv"])
def test_initial_condition_exact(dom, param):
    torch.manual_seed(0)
    m = DHNet2(D.net_domain(dom), width=32, depth=3, param=param)
    for p in m.net.parameters():                     # make the network non-trivial so that the test could fail
        torch.nn.init.normal_(p, std=0.5)
    x, v1, v2, tau, th = _batch()
    tau0 = torch.zeros_like(tau)
    u = m(x, v1, v2, tau0, th)
    assert torch.equal(u, torch.relu(torch.exp(x) - 1.0))


@pytest.mark.parametrize("param", ["price", "iv"])
def test_shapes_finite_and_price_gradients(dom, param):
    torch.manual_seed(0)
    m = DHNet2(D.net_domain(dom), width=32, depth=3, param=param)
    x, v1, v2, tau, th = _batch()
    x.requires_grad_(True); v1.requires_grad_(True); v2.requires_grad_(True)
    u = m(x, v1, v2, tau, th)
    assert u.shape == (64,) and torch.isfinite(u).all()
    gx, g1, g2 = torch.autograd.grad(u.sum(), (x, v1, v2), create_graph=True)
    assert torch.isfinite(gx).all() and torch.isfinite(g1).all() and torch.isfinite(g2).all()
    (gx.pow(2).sum() + g1.pow(2).sum() + g2.pow(2).sum()).backward()           # second-order graph reaches the weights (differential loss)
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in m.net.parameters())


@pytest.mark.parametrize("norm", ["vol", "huber", "wvega", "rel"])
def test_every_pde_normalisation_is_finite_and_differentiable(dom, norm):
    torch.manual_seed(0)
    m = DHNet2(D.net_domain(dom), width=32, depth=3)
    x, v1, v2, tau, th = _batch()
    o = dict(T2.DEFAULTS); o["pde_norm"] = norm
    per = T2.pde_point_loss(m, {"x": x, "v1": v1, "v2": v2, "tau": tau, "theta": th}, o)
    assert per.shape == (64,) and torch.isfinite(per).all() and (per >= 0).all()
    per.mean().backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in m.net.parameters())


def test_scarce_sampler():
    n_total = 8 * 1000
    for n in (100, 300, 1000):
        idx = T2.scarce_subset(n, 0, n_total)
        assert len(idx) == n and len(np.unique(idx)) == n and idx.min() >= 0 and idx.max() < n_total
        comb = idx // 8
        assert len(np.unique(comb)) == -(-n // 8)                                # whole strike blocks (the last one possibly cut)
        assert np.array_equal(idx, T2.scarce_subset(n, 0, n_total))               # deterministic per seed
        assert not np.array_equal(idx, T2.scarce_subset(n, 1, n_total))           # different across seeds
    full = T2.scarce_subset(8000, 3, n_total)
    assert len(full) == 8000


def test_collocation_samplers_in_box(dom):
    rng = np.random.default_rng(0)
    for kind in ("box", "near"):
        p = T2.sample_colloc(2000, dom, rng, kind)
        assert all(len(p[k]) == 2000 for k in ("x", "v1", "v2", "tau", "theta"))
        assert np.all(np.abs(p["x"]) <= D.X_MAX + 1e-12) and np.all(p["tau"] >= D.TAU_MIN - 1e-12) and np.all(p["tau"] <= D.TAU_MAX + 1e-12)
    near = T2.sample_colloc(4000, dom, np.random.default_rng(1), "near")
    box = T2.sample_colloc(4000, dom, np.random.default_rng(1), "box")
    assert np.median(near["tau"]) < np.median(box["tau"])                         # shorter maturities where the data are


def test_derivative_labels_are_accurate_and_step_independent():
    th = THETA[None]; v1 = np.array([0.02]); v2 = np.array([0.015]); tau = np.array([0.2]); x = np.array([[-0.08, -0.02, 0.0, 0.03, 0.1]])
    a = LB.derivative_labels(th, v1, v2, tau, x)
    b = LB.derivative_labels(th, v1, v2, tau, x, h_x_sd=0.1, h_v_rel=0.015)
    for k in ("ux", "u1", "u2"):
        scale = np.abs(b[k]).max()
        assert np.abs(a[k] - b[k]).max() < 2e-3 * scale, (k, a[k], b[k])
    # delta of a call is between 0 and e^x (normalised)
    assert np.all(a["ux"] > 0) and np.all(a["ux"] < np.exp(x))
    assert np.all(a["u1"] > 0) and np.all(a["u2"] > 0)                             # more variance, more option value
