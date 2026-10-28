"""The wide-box Double Heston surrogate's domain and labels (plan Step 4; settings in configs/pinn3.yaml, driver dh2/pinn2/final_wide.py).

Why a wider box: 81.8% of the 2,430 jump-model days have a structural parameter outside the box of results/pinn and results/pinn2 (xi_fast on 79.3%:
median 0.86 against [1.486, 2.0]), the box edge is a cliff (results/pinn2/validity400: 5.4-6.0 vol points outside against 0.013 inside), 16% of the
paired test days have the exact diffusion optimum outside it, and quotes beyond tau = 0.6 (9.6% of fit quotes) never reach the global stage.

  domain  the union of the development-period diffusion fits (the walk-forward sets stored in results/pinn/domain.json) and the development-period
          jump-model fits' diffusion parts (outputs/parameters_dhj_main.csv before 2022-01-01), with the margin rule of dh2.pinn.data.build_domain
          (x margin on positive parameters, +-rho_margin on correlations), clipped to the calibrator's bounds; tau from 1 day to tau_max; labels out
          to |ln F/K| = x_max, wider than the quotes (0.22), because the jump mixing (dh2/pinn2/jumpmix.py) evaluates the network away from the money.
          The last holdout_frac of each source's development days are held out (real held-out parameters), as in results/pinn.
  labels  sampled exactly as dh2.pinn.data.make_dataset (half jittered development sets, half the box; strikes dense near the money), priced by the
          project pricer with EXACT derivatives (dh2.pricegrad.normalized_call_and_grads): u_x, u_v1, u_v2 for the differential loss and the 8
          structural sensitivities 'uth' for the pre-registered ablation (results/pinn_wide/PROTOCOL.md).
Nothing from 2022 on is used for the box or the training sets (asserted); the test-period fits are stored only to report coverage.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dh2 import calib, pricegrad as PG  # noqa: E402
from dh2.pinn import data as D  # noqa: E402

CFG = ROOT / "configs" / "pinn3.yaml"
OUT = ROOT / "results" / "pinn_wide"
CACHE = ROOT / "data" / "cache" / "pinn_wide"
CUTOFF = date(2022, 1, 1)
_POS = D._POS
LABEL_KEYS = ["x", "v1", "v2", "tau", "theta", "u", "u_otm", "iv", "vega", "ux", "u1", "u2", "uth"]


def load_cfg(path=None) -> dict:
    """configs/pinn3.yaml, or the file named by WIDE_CFG (smoke runs with small label sets)."""
    import os
    return yaml.safe_load(open(path or os.environ.get("WIDE_CFG") or CFG))


def _dhj_sets():
    """(eta, state, days) of the jump-model fits, development and test period, in the walk-forward 'eta' order (kappa1, theta1, xi1, rho1, dk, ...)."""
    j = pd.read_csv(ROOT / "outputs" / "parameters_dhj_main.csv", parse_dates=["date"]).sort_values("date")
    eta = np.c_[j.kappa_slow, j.theta_slow, j.xi_slow, j.rho_slow, j.kappa_fast - j.kappa_slow, j.theta_fast, j.xi_fast, j.rho_fast]
    idx = [1, 2, 3, 4, 6, 7, 8, 9]                                   # the fits lie inside the calibrator's bounds; the CSV's rounding puts dk = 15.000044
    lo_b, hi_b = (np.array(b, float)[idx] for b in calib.BOUNDS["dh"])  # on the 14% of days where dk sits on its bound, so clip that round-off away
    eta = np.clip(eta, lo_b, hi_b)
    st = np.c_[j.v0_slow, j.v0_fast]
    days = np.array([d.date() for d in j.date])
    dev = days < CUTOFF
    return (eta[dev], st[dev], days[dev]), (eta[~dev], st[~dev], days[~dev])


def build_wide_domain(cfg: dict | None = None) -> dict:
    cfg = cfg or load_cfg()
    c = cfg["domain"]
    base = json.loads((ROOT / "results" / "pinn" / "domain.json").read_text())
    dh_tr_e, dh_tr_s = np.array(base["train_eta"], float), np.array(base["train_state"], float)
    dh_ho_e, dh_ho_s = np.array(base["ho_eta"], float), np.array(base["ho_state"], float)
    assert all(date.fromisoformat(d) < CUTOFF for d in base["ho_days"] + base["train_days"])
    (je, js, jd), (te, ts, td) = _dhj_sets()
    assert all(d < CUTOFF for d in jd)
    n_tr = int(round(len(je) * (1 - c["holdout_frac"])))
    eta_all = np.vstack([dh_tr_e, dh_ho_e, je])
    lo, hi = eta_all.min(0), eta_all.max(0)
    m, rm = c["margin"], c["rho_margin"]
    elo = np.where(_POS, lo / m, lo - rm)
    ehi = np.where(_POS, hi * m, hi + rm)
    idx = [1, 2, 3, 4, 6, 7, 8, 9]                                   # structural entries of the calibrator's internal vector
    lo_b, hi_b = (np.array(b, float)[idx] for b in calib.BOUNDS["dh"])
    elo, ehi = np.maximum(elo, lo_b), np.minimum(ehi, hi_b)
    for j in (3, 7):
        elo[j], ehi[j] = max(elo[j], -0.99), min(ehi[j], 0.99)
    return {
        "eta_lo": elo, "eta_hi": ehi, "v_lo": np.array([c["v_range"][0]] * 2), "v_hi": np.array([c["v_range"][1]] * 2),
        "tau_lo": c["tau_min_days"] / 365.0, "tau_hi": float(c["tau_max"]), "x_max": float(c["x_max"]),
        "train_eta": np.vstack([dh_tr_e, je[:n_tr]]), "train_state": np.vstack([dh_tr_s, js[:n_tr]]),
        "ho_eta": np.vstack([dh_ho_e, je[n_tr:]]), "ho_state": np.vstack([dh_ho_s, js[n_tr:]]),
        "ho_days": list(base["ho_days"]) + [d.isoformat() for d in jd[n_tr:]],
        "train_days": list(base["train_days"]) + [d.isoformat() for d in jd[:n_tr]],
        "test_eta": te, "test_state": ts, "test_days": [d.isoformat() for d in td],
        "sources": {"dh_train": len(dh_tr_e), "dh_holdout": len(dh_ho_e), "dhj_train": n_tr, "dhj_holdout": len(je) - n_tr},
    }


def coverage(dom: dict) -> pd.DataFrame:
    """Share of fitted days whose parameters lie inside a box: the old box and the wide one, for the jump-model fits (dev and test) and the
    diffusion fits stored in results/pinn/domain.json."""
    base = json.loads((ROOT / "results" / "pinn" / "domain.json").read_text())
    old = {"eta_lo": np.array(base["eta_lo"]), "eta_hi": np.array(base["eta_hi"]), "v_lo": np.array(base["v_lo"]), "v_hi": np.array(base["v_hi"])}
    (je, js, _), (te, ts, _) = _dhj_sets()
    sets = {"dhj dev": (je, js), "dhj test": (te, ts), "dh dev (train+holdout)": (np.vstack([base["train_eta"], base["ho_eta"]]),
                                                                                  np.vstack([base["train_state"], base["ho_state"]]))}
    if base.get("test_eta"):
        sets["dh test"] = (np.array(base["test_eta"]), np.array(base["test_state"]))
    rows = []
    for name, (e, s) in sets.items():
        rows.append({"fits": name, "days": len(e), "inside_old_box": float(D.in_domain(old, e, s).mean()), "inside_wide_box": float(D.in_domain(dom, e, s).mean())})
    return pd.DataFrame(rows)


def save_domain(dom: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "domain.json"
    f.write_text(json.dumps({k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in dom.items()}, default=str))
    return f


def load_domain() -> dict:
    d = json.loads((OUT / "domain.json").read_text())
    for k in ("eta_lo", "eta_hi", "v_lo", "v_hi", "train_eta", "train_state", "ho_eta", "ho_state", "test_eta", "test_state"):
        if k in d:
            d[k] = np.array(d[k], float)
    return d


def _label_block(args):
    theta, v1, v2, tau, x = args
    k, m = x.shape
    out = {kk: np.empty((k, m)) for kk in ("u", "ux", "u1", "u2")}
    out["uth"] = np.empty((k, m, 8))
    for i in range(k):
        xp = np.array(D.theta_to_pricer(theta[i], v1[i], v2[i]))
        u, ux, J = PG.normalized_call_and_grads("dh", xp, x[i], float(tau[i]))
        out["u"][i], out["ux"][i], out["u1"][i], out["u2"][i] = u, ux, J[:, 0], J[:, 5]
        out["uth"][i] = J[:, [1, 2, 3, 4, 6, 7, 8, 9]]
    return out


def make_labels(dom: dict, n: int, seed: int, n_x_per: int = 8, p_emp: float = 0.5, source: str = "train", workers: int = 1) -> dict:
    """n labelled rows (a multiple of n_x_per): exactly dh2.pinn.data.make_dataset's sampling (with the domain's tau and x ranges), exact prices
    and exact derivatives.  source 'holdout' samples the held-out development sets without jitter (a real-parameter check set)."""
    rng = np.random.default_rng(seed)
    k = n // n_x_per
    theta, v1, v2 = D.sample_params(k, dom, rng, p_emp, source)
    tau = D.sample_tau(k, rng, dom["tau_lo"], dom["tau_hi"])
    th_r, v1_r, v2_r, tau_r = np.repeat(theta, n_x_per, 0), np.repeat(v1, n_x_per), np.repeat(v2, n_x_per), np.repeat(tau, n_x_per)
    x = D.sample_x(th_r, v1_r, v2_r, tau_r, rng, dom["x_max"]).reshape(k, n_x_per)
    step = 2000
    jobs = [(theta[s:s + step], v1[s:s + step], v2[s:s + step], tau[s:s + step], x[s:s + step]) for s in range(0, k, step)]
    if workers > 1:
        from multiprocessing import Pool
        with Pool(workers) as p:
            parts = p.map(_label_block, jobs)
    else:
        parts = [_label_block(j) for j in jobs]
    lab = {kk: np.concatenate([q[kk] for q in parts]) for kk in parts[0]}
    out = {"x": x.reshape(-1), "v1": v1_r, "v2": v2_r, "tau": tau_r, "theta": th_r, "u": lab["u"].reshape(-1), "ux": lab["ux"].reshape(-1),
           "u1": lab["u1"].reshape(-1), "u2": lab["u2"].reshape(-1), "uth": lab["uth"].reshape(-1, 8)}
    otm = D.exact_otm(out["u"], out["x"])
    iv = D.implied_vol_unit(np.maximum(otm, 1e-14), out["x"], out["tau"])
    out["u_otm"], out["iv"] = otm, iv
    out["vega"] = np.maximum(D.vega_per_point(out["x"], out["tau"], np.where(np.isfinite(iv), iv, 0.15)), D.VEGA_FLOOR)
    return out


def labels(dom: dict, kind: str, cfg: dict | None = None, workers: int = 1) -> tuple[dict, Path]:
    """Cached label sets: kind 'train' (cfg data.n_train), 'val' (monitoring, same distribution), 'holdout' (held-out development parameters)."""
    cfg = cfg or load_cfg()
    d = cfg["data"]
    n, seed, p, src = {"train": (d["n_train"], d["seed_train"], cfg["domain"]["p_emp"], "train"),
                       "val": (d["n_val"], d["seed_val"], cfg["domain"]["p_emp"], "train"),
                       "holdout": (d["n_val"], d["seed_val"] + 7, 1.0, "holdout")}[kind]
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{kind}_{n}_{seed}.npz"
    if f.exists():
        z = np.load(f)
        return {k: z[k].astype(np.float64) for k in z.files}, f
    out = make_labels(dom, n, seed, d["n_x_per"], p, src, workers)
    np.savez(f, **{k: out[k].astype(np.float64 if k == "u" else np.float32) for k in LABEL_KEYS})
    return out, f
