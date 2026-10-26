"""Exact first-derivative labels (delta-like u_x, variance sensitivities u_v1, u_v2) of the normalised price u = C/(K DF), for 'differential
machine learning' (Huge & Savine): the ANN is trained on exact prices AND exact sensitivities from the project's pricer.

The pricer returns prices only, so the sensitivities are finite differences OF EXACT PRICES with small steps (the same device the PDE check in
dh2/pinn/pde.py uses): u_x by a five-point stencil in x (step 0.2 Black standard deviations), u_v by a central difference with step 3% of v.
The error of this labelling is measured (finite-difference truncation vs a finer step) and written to results/pinn2/tables/label_check.csv.
Rows come in blocks of n_x_per = 8 strikes that share (theta, v1, v2, tau), exactly like dh2/pinn/data.make_dataset.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2.pinn import data as D  # noqa: E402

CACHE = ROOT / "data" / "cache" / "pinn2"
H_X_SD = 0.2          # x step as a multiple of the Black sd sqrt(w)
H_V_REL = 0.03        # v step as a fraction of v


def derivative_labels(theta, v1, v2, tau, x, h_x_sd: float = H_X_SD, h_v_rel: float = H_V_REL) -> dict:
    """theta (k,8), v1, v2, tau (k,), x (k, m): exact u_x, u_v1, u_v2 at every (row, strike) by finite differences of exact prices.
    Returns arrays of shape (k, m)."""
    theta = np.asarray(theta, float); v1 = np.asarray(v1, float); v2 = np.asarray(v2, float); tau = np.asarray(tau, float)
    k, m = x.shape
    sd = np.sqrt(D.total_variance(theta, v1, v2, tau))
    hx = (h_x_sd * sd)[:, None]
    offs = (-2.0, -1.0, 1.0, 2.0)
    X = np.concatenate([x + o * hx for o in offs], 1)
    U = D.pricer_call(theta, v1, v2, tau, X).reshape(k, 4, m)
    ux = (U[:, 0] - 8.0 * U[:, 1] + 8.0 * U[:, 2] - U[:, 3]) / (12.0 * hx)
    h1 = h_v_rel * v1; h2 = h_v_rel * v2
    u1p = D.pricer_call(theta, v1 + h1, v2, tau, x); u1m = D.pricer_call(theta, v1 - h1, v2, tau, x)
    u2p = D.pricer_call(theta, v1, v2 + h2, tau, x); u2m = D.pricer_call(theta, v1, v2 - h2, tau, x)
    return {"ux": ux, "u1": (u1p - u1m) / (2 * h1[:, None]), "u2": (u2p - u2m) / (2 * h2[:, None])}


def train_derivative_labels(cfg: dict, dom: dict, n_x_per: int = 8) -> dict:
    """Derivative labels aligned row by row with TR.labelled(cfg, dom, 'train'); cached under data/cache/pinn2/."""
    from dh2.pinn import train as TR
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "dlabels_train.npz"
    if f.exists():
        z = np.load(f)
        return {k: z[k].astype(np.float64) for k in ("ux", "u1", "u2")}
    d = TR.labelled(cfg, dom, "train")
    n = len(d["x"]); k = n // n_x_per
    th = d["theta"].reshape(k, n_x_per, 8)[:, 0]
    v1 = d["v1"].reshape(k, n_x_per)[:, 0]; v2 = d["v2"].reshape(k, n_x_per)[:, 0]; tau = d["tau"].reshape(k, n_x_per)[:, 0]
    x = d["x"].reshape(k, n_x_per)
    out = {"ux": np.empty((k, n_x_per)), "u1": np.empty((k, n_x_per)), "u2": np.empty((k, n_x_per))}
    t0 = time.time(); step = 5000
    for s in range(0, k, step):
        r = derivative_labels(th[s:s + step], v1[s:s + step], v2[s:s + step], tau[s:s + step], x[s:s + step])
        for kk in out:
            out[kk][s:s + step] = r[kk]
        print(f"derivative labels {min(s + step, k)}/{k}  {time.time() - t0:.0f}s", flush=True)
    flat = {kk: v.reshape(-1) for kk, v in out.items()}
    np.savez(f, **{kk: v.astype(np.float32) for kk, v in flat.items()})
    return flat


if __name__ == "__main__":
    from dh2.pinn import train as TR
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    train_derivative_labels(cfg, dom)
