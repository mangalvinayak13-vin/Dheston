"""Delta-hedging test of the neural surrogates (EXPLORATORY; design fixed here before the first run).

    python3 scripts/exp_hedging.py           # results/hedging/{per_run.csv, summary.csv}; README.md is written by hand after reading the tables

QUESTION: when a network's delta is used to hedge an option on simulated Double Heston paths, how large is the hedging error compared with hedging with the EXACT delta?
This is the practical meaning of gamma/delta accuracy.  A better PINN/hybrid should show a smaller hedging error than a data-only network if its Greeks are better.

DESIGN (all choices fixed before running, none tuned on the outcome)
* Parameter sets (v2, 11 Oct 2026): up to 6 distinct (theta, v1, v2) states from the DEVELOPMENT 'mix' set with moderate vol-of-vol (<= 0.8), mean reversion (<= 5) and variance levels, each screened so that
  < 5% of simulated (path, step) states leave the networks' training box.  (The first version used 8 calibrated real-chain sets; all have sigma2 = 2.0 and the simulated variance was below the
  networks' training floor in ~80% of states, so that run, results/hedging/, says nothing about the networks and is NOT to be quoted.)
* Option: European call, maturity T = 30/365, forward F0 = 1, strike K = exp(-x0), r = q = 0, x0 in {-0.05 (5% OTM), 0 (ATM), +0.05 (5% ITM)}.
* Paths: 1,000 antithetic pairs (2,000 paths) of the Double Heston model under the forward measure, Andersen QE scheme (dh2.mc._qe_step), 21 equal hedge dates (about 1.4 days), fixed seed.
  EVERY hedger sees the same paths.
* Hedge: hold delta_i forwards from t_i to t_{i+1}, i = 0..20.  Hedging error E = payoff - C0 - sum_i delta_i (F_{i+1} - F_i), where C0 is the EXACT initial price (same for all hedgers).
* Hedgers: exact delta (central finite difference of the COS pricer, step h = 0.002 in x: the discretisation floor); Black-Scholes delta at the initial implied vol held constant (constant-vol baseline);
  the networks' delta by automatic differentiation (Surrogate.greeks): ann_r3, dann_r3, pinn_new_r3, hybrid_r3 (30,000 steps, seeds 0-2) and the 100,000-step runs (hybrid, differential ANN) when their checkpoints exist.
* Network inputs are clipped to the training box (|x| <= 0.30, v in [0.0016, 0.36]); the share of clipped (path, step) pairs is reported (identical states for every hedger).
* Metric: std(E)/C0 and mean(E)/C0 (percent of the initial option price), averaged over the 8 parameter sets, per (option, hedger); per-network numbers are averaged over seeds and the SD over seeds is reported.
  Lower std is better.  A network 'matches the exact hedge' if its std is within 10% of the exact-delta std.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dh2 import mc as MC  # noqa: E402
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn import validate as V  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402

OUT = ROOT / "results" / "hedging_v2"          # the first run (results/hedging) is invalid for the networks: see the note in main()
OUT.mkdir(parents=True, exist_ok=True)
CK = ROOT / "results" / "pinn2" / "checkpoints"
T_MAT, N_STEPS, N_PAIRS, H_FD = 30 / 365, 21, 1000, 0.002
X0S = (-0.05, 0.0, 0.05)
N_SETS = 6


def simulate(theta, v1, v2, seed=20261010):
    """Paths of z = ln(F_t/F_0) and the two variance factors at the N_STEPS+1 hedge dates (QE scheme, antithetic pairs)."""
    kappa1, th1, xi1, rho1, kappa2, th2, xi2, rho2 = (float(t) for t in theta)
    dt = T_MAT / N_STEPS
    rng = np.random.default_rng(seed)
    n = N_PAIRS
    st = {"o": [np.full(n, float(v1)), np.full(n, float(v2)), np.zeros(n)], "m": [np.full(n, float(v1)), np.full(n, float(v2)), np.zeros(n)]}
    Z = np.zeros((2 * n, N_STEPS + 1))
    V1 = np.full((2 * n, N_STEPS + 1), float(v1))
    V2 = np.full((2 * n, N_STEPS + 1), float(v2))
    for i in range(N_STEPS):
        zva, zvb, zx = rng.standard_normal(n), rng.standard_normal(n), rng.standard_normal(n)
        ua, ub = rng.random(n), rng.random(n)
        for k, (tag, sg) in enumerate((("o", 1.0), ("m", -1.0))):
            va, vb, z = st[tag]
            ua_, ub_ = (ua, ub) if sg > 0 else (1.0 - ua, 1.0 - ub)
            va2, K0a, K1a, K2a, K3a, K4a, _ = MC._qe_step(va, kappa1, th1, xi1, rho1, dt, sg * zva, ua_)
            vb2, K0b, K1b, K2b, K3b, K4b, _ = MC._qe_step(vb, kappa2, th2, xi2, rho2, dt, sg * zvb, ub_)
            drift = K0a + K1a * va + K2a * va2 + K0b + K1b * vb + K2b * vb2
            var = K3a * va + K4a * va2 + K3b * vb + K4b * vb2
            z2 = z + drift + np.sqrt(var) * sg * zx
            st[tag] = [va2, vb2, z2]
            sl = slice(k * n, (k + 1) * n)
            Z[sl, i + 1], V1[sl, i + 1], V2[sl, i + 1] = z2, va2, vb2
    return Z, V1, V2


def exact_u(theta, v1, v2, tau, x):
    """Exact normalised call u(x) = C/(K DF) by COS: one state per row (v1, v2 arrays of length n), x of shape (n, k)."""
    n = len(v1)
    return D.cos_call(np.tile(np.asarray(theta, float), (n, 1)), v1, v2, np.full(n, tau), x)


def run_set(theta, v1_0, v2_0, nets):
    """nets: dict 'method|seed' -> Surrogate.  Returns rows (option, hedger) of hedging-error statistics."""
    Z, V1, V2 = simulate(theta, v1_0, v2_0)
    npaths = Z.shape[0]
    F = np.exp(Z)
    dF = np.diff(F, axis=1)
    rows = []
    for x0 in X0S:
        K = np.exp(-x0)
        c0 = float(exact_u(theta, np.array([v1_0]), np.array([v2_0]), T_MAT, np.array([[x0]]))[0, 0]) * K
        payoff = np.maximum(F[:, -1] - K, 0.0)
        iv = float(D.implied_vol_unit(np.array([max(float(D.exact_otm(c0 / K, x0)), 1e-14)]), np.array([x0]), np.array([T_MAT]))[0])
        deltas = {name: np.empty((npaths, N_STEPS)) for name in ["exact", "bs_constant_vol"] + list(nets)}
        clipped = 0
        for i in range(N_STEPS):
            tau = T_MAT - i * T_MAT / N_STEPS
            x = np.log(F[:, i] / K)
            u = exact_u(theta, V1[:, i], V2[:, i], tau, np.stack([x - H_FD, x + H_FD], axis=1))
            deltas["exact"][:, i] = (u[:, 1] - u[:, 0]) / (2 * H_FD) / F[:, i]
            sd = iv * np.sqrt(tau)
            deltas["bs_constant_vol"][:, i] = ndtr((x + 0.5 * sd ** 2) / sd)
            xc = np.clip(x, -D.X_MAX, D.X_MAX)
            v1c, v2c = np.clip(V1[:, i], D.V_MIN, D.V_MAX), np.clip(V2[:, i], D.V_MIN, D.V_MAX)
            clipped += int(((xc != x) | (v1c != V1[:, i]) | (v2c != V2[:, i])).sum())
            for name, sur in nets.items():
                g = sur.greeks(np.exp(xc) * K, np.full(npaths, K), np.full(npaths, tau), np.ones(npaths), np.tile(theta, (npaths, 1)), v1c, v2c)
                deltas[name][:, i] = g["delta_F"]
        for name, d in deltas.items():
            err = payoff - c0 - (d * dF).sum(axis=1)
            rows.append({"x0": x0, "hedger": name, "c0": c0, "err_std_pct": 100 * err.std() / c0, "err_mean_pct": 100 * err.mean() / c0, "clipped_share": clipped / (npaths * N_STEPS)})
    return rows


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    # v2 (11 Oct): the calibrated real-chain parameter sets all have sigma2 at its bound (2.0) and fast kappa2, so the simulated variance sits below the networks' training floor in ~80% of
    # states (first run, results/hedging, INVALID for the networks).  Parameter sets now come from the DEVELOPMENT 'mix' set, restricted to moderate vol-of-vol / mean reversion / variance
    # levels, and each is screened by a quick simulation: kept only if < 5% of (path, step) states leave the training box (|z| > 0.25 or v outside [V_MIN, V_MAX]).
    sets = V.eval_sets(cfg, dom)["mix"]
    key = np.round(np.c_[sets["theta"], sets["v1"], sets["v2"]], 8)
    _, first = np.unique(key, axis=0, return_index=True)
    cand = [i for i in np.sort(first) if sets["theta"][i][2] <= 0.8 and sets["theta"][i][6] <= 0.8 and sets["theta"][i][0] <= 5 and sets["theta"][i][4] <= 5
            and 0.004 <= sets["v1"][i] <= 0.1 and 0.004 <= sets["v2"][i] <= 0.1]
    pick = []
    for i in cand[:: max(1, len(cand) // 80)]:
        Zs, Va, Vb = simulate(sets["theta"][i], float(sets["v1"][i]), float(sets["v2"][i]))
        out = ((np.abs(Zs) > 0.25) | (Va < D.V_MIN) | (Va > D.V_MAX) | (Vb < D.V_MIN) | (Vb > D.V_MAX)).mean()
        if out < 0.05:
            pick.append(i)
        if len(pick) == N_SETS:
            break
    print(f"{len(cand)} candidate parameter sets, {len(pick)} kept after the in-box screen", flush=True)
    nets = {}
    for seed in (0, 1, 2):
        for m, pre, tag in (("ann_r3", "m1_", ""), ("dann_r3", "m1_", ""), ("pinn_new_r3", "m1_", ""), ("hybrid_r3", "m1_", ""), ("hybrid_r3", "m1long_", "_100k"), ("dann_r3", "m1long_", "_100k")):
            f = CK / f"{pre}{m}_s{seed}.pt"
            if f.exists():
                nets[f"{m}{tag}|{seed}"] = load_surrogate(f, device="cpu")
    print("networks:", sorted(nets), flush=True)
    all_rows = []
    for si, idx in enumerate(pick):
        rows = run_set(sets["theta"][idx], float(sets["v1"][idx]), float(sets["v2"][idx]), nets)
        for r in rows:
            r["param_set"] = si
        all_rows += rows
        print(f"parameter set {si + 1}/{N_SETS} done", flush=True)
    df = pd.DataFrame(all_rows)
    df["method"] = df.hedger.str.split("|").str[0]
    df["seed"] = df.hedger.str.split("|").str[1]
    df.to_csv(OUT / "per_run.csv", index=False)
    per = df.groupby(["x0", "method", "hedger"], dropna=False)[["err_std_pct", "err_mean_pct", "clipped_share"]].mean().reset_index()
    summ = per.groupby(["x0", "method"]).agg(std_mean=("err_std_pct", "mean"), std_sd_over_seeds=("err_std_pct", "std"), bias_mean=("err_mean_pct", "mean"), clipped=("clipped_share", "mean")).reset_index()
    summ.to_csv(OUT / "summary.csv", index=False)
    pd.set_option("display.width", 200)
    print(summ.round(3).to_string(index=False))
