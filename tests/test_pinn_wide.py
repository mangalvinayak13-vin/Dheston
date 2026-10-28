"""Tests for the wide-box surrogate pieces (dh2/pinn2/wide.py, the new options of dh2/pinn2/train2.py).  Run:  python3 -m pytest tests/test_pinn_wide.py -q

What they pin down:
  - the wide box contains every development-period fit it was built from (diffusion and jump-model), is inside the calibrator's bounds, and uses no
    day from 2022 on; it is a superset of the box of results/pinn
  - for the box of results/pinn, the domain-aware samplers draw exactly what they drew before (the old networks stay reproducible)
  - the wide labels' exact derivatives (u_x, u_v1, u_v2, structural sensitivities) agree with central differences of exact prices, in the wider ranges
  - train2 runs with labels_npz, lam_sens and ckpt_dir, and saves a checkpoint that carries the wide domain
"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import torch

torch.set_num_threads(2)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2 import calib  # noqa: E402
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn2 import wide as W  # noqa: E402


@pytest.fixture(scope="module")
def dom():
    return W.build_wide_domain()


def test_wide_box_contains_its_sources_and_the_old_box(dom):
    (je, js, jd), _ = W._dhj_sets()
    assert all(d < date(2022, 1, 1) for d in jd)
    base = json.loads((ROOT / "results" / "pinn" / "domain.json").read_text())
    dh_e = np.vstack([base["train_eta"], base["ho_eta"]]); dh_s = np.vstack([base["train_state"], base["ho_state"]])
    assert D.in_domain(dom, je, js).all() and D.in_domain(dom, dh_e, dh_s).all()
    assert np.all(dom["eta_lo"] <= np.array(base["eta_lo"]) + 1e-12) and np.all(dom["eta_hi"] >= np.array(base["eta_hi"]) - 1e-12)
    idx = [1, 2, 3, 4, 6, 7, 8, 9]
    lo_b, hi_b = (np.array(b, float)[idx] for b in calib.BOUNDS["dh"])
    assert np.all(dom["eta_lo"] >= lo_b - 1e-12) and np.all(dom["eta_hi"] <= hi_b + 1e-12)
    assert dom["tau_hi"] > 0.6 and dom["x_max"] > 0.3
    assert all(date.fromisoformat(d) < date(2022, 1, 1) for d in dom["train_days"] + dom["ho_days"])


def test_old_box_samplers_draw_what_they_drew_before():
    base = json.loads((ROOT / "results" / "pinn" / "domain.json").read_text())
    old = {k: (np.array(v, float) if isinstance(v, list) and k != "ho_days" and k != "train_days" else v) for k, v in base.items()}
    a = D.sample_inputs(500, old, np.random.default_rng(3))
    rng = np.random.default_rng(3)                                   # the original code path: module constants
    theta, v1, v2 = D.sample_params(500, old, rng, 0.5, "train")
    tau = D.sample_tau(500, rng)
    x = D.sample_x(theta, v1, v2, tau, rng)
    assert np.array_equal(a["tau"], tau) and np.array_equal(a["x"], x) and np.array_equal(a["theta"], theta)


def test_wide_labels_have_exact_derivatives(dom):
    lab = W.make_labels(dom, 64, seed=17)
    assert lab["tau"].max() <= dom["tau_hi"] and np.abs(lab["x"]).max() <= dom["x_max"]
    for i in (0, 8, 24, 40):                                        # one strike of a few (theta, state, tau) blocks
        th, v1, v2, tau, x = lab["theta"][i], lab["v1"][i], lab["v2"][i], lab["tau"][i], lab["x"][i]
        f = lambda th_, a1, a2, xx: D.pricer_call(th_[None], [a1], [a2], [tau], np.array([[xx]]))[0, 0]
        assert abs(lab["u"][i] - f(th, v1, v2, x)) < 1e-12
        h = 1e-4
        assert abs(lab["ux"][i] - (f(th, v1, v2, x + h) - f(th, v1, v2, x - h)) / (2 * h)) < 1e-5
        h1 = 1e-4 * v1
        assert abs(lab["u1"][i] - (f(th, v1 + h1, v2, x) - f(th, v1 - h1, v2, x)) / (2 * h1)) < 1e-5 * max(1.0, abs(lab["u1"][i]))
        for j in (1, 6):                                           # theta1 and sigma2
            e = np.zeros(8); e[j] = 1e-5 * max(abs(th[j]), 1e-2)
            fd = (f(th + e, v1, v2, x) - f(th - e, v1, v2, x)) / (2 * e[j])
            assert abs(lab["uth"][i, j] - fd) < 1e-5 * max(1.0, abs(fd))


def test_train2_runs_with_wide_labels_and_saves_the_wide_domain(dom, tmp_path):
    from dh2.pinn import train as TR
    from dh2.pinn2 import train2 as T2
    from dh2.pinn2.model2 import load_surrogate
    lab = W.make_labels(dom, 800, seed=21)
    f = tmp_path / "lab.npz"
    np.savez(f, **{k: lab[k] for k in W.LABEL_KEYS})
    val = W.make_labels(dom, 160, seed=22)
    cfg = TR.load_cfg(); cfg["device"] = "cpu"
    opts = {"width": 32, "depth": 2, "steps": 4, "eval_every": 4, "lam_diff": 0.003, "lam_pde": 0.03, "lam_sens": 0.003, "pool": 2000, "batch_pde": 64,
            "batch_data": 128, "batch_bc": 64, "labels_npz": str(f), "ckpt_dir": str(tmp_path / "ck"), "tab_dir": str(tmp_path / "tab")}
    r = T2.train2("t_wide", cfg, dom, seed=0, opts=opts, device="cpu", val=val, save=True, verbose=False)
    assert np.isfinite(r["hist"][-1]["L_sens"]) and np.isfinite(r["hist"][-1]["L_data"])
    s = load_surrogate(tmp_path / "ck" / "t_wide.pt")
    assert abs(s.domain["tau_hi"] - dom["tau_hi"]) < 1e-12 and abs(s.domain["x_max"] - dom["x_max"]) < 1e-12
