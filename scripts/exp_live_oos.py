"""Live out-of-sample check on recorded Upstox chains (EARLY LIVE RESULTS, SMALL SAMPLE; protocol written first in results/live_oos/PREREG.md).

    python3 scripts/exp_live_oos.py         # results/live_oos/{per_snapshot.csv, summary.json}

Per snapshot (one expiry, ~41 strikes): the structure is frozen at the last daily fit (walk-forward), the two volatility states (v1, v2) are refit on the live OTM mid quotes with
(a) the exact pricer and (b) the final surrogate (hybrid 400k + EMA, seeds 0-2 ensemble); reported: fit error, surrogate-vs-exact pricing error at the exact-fitted state, time."""
import glob
import json
import os
import pickle
import sys
import time
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_k] = "1"
import numpy as np
import pandas as pd
import torch
from joblib import Parallel, delayed
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
torch.set_num_threads(1)
from dh2 import calib  # noqa: E402
from dh2.pinn import data as D  # noqa: E402
from dh2.pinn import train as TR  # noqa: E402
from dh2.pinn2.model2 import load_surrogate  # noqa: E402
from exp_ensemble import Ensemble  # noqa: E402

OUT = ROOT / "results" / "live_oos"
CK = ROOT / "results" / "pinn2" / "checkpoints"
REC = Path("/Users/vinayakmangal/.claude/jobs/5f0f09be/tmp/dh-live-chain/data")


def load_snapshot(f):
    d = json.load(open(f))
    S, F, T, r = d["spot"], d["forward"], d["t"], d["rate"]
    q = r - np.log(F / S) / T
    rows = [x for x in d["rows"] if x.get("call_bid", 0) and x.get("call_ask", 0) and x.get("put_bid", 0) and x.get("put_ask", 0)]
    K = np.array([x["strike"] for x in rows], float)
    is_call = K >= F
    mid = np.where(is_call, [x["call"] for x in rows], [x["put"] for x in rows]).astype(float)
    # OTM mid -> call-equivalent by put-call parity under the forward, then the model's normalisation u = C / (K e^{-rT})
    df = np.exp(-r * T)
    call = np.where(is_call, mid, mid + df * (F - K))
    kdf = K * df
    x = np.log(F / K)
    ref = {"x": x, "tau": np.full(len(K), T), "u": call / kdf, "kdf": kdf, "K": K}
    ref["u_otm"] = D.exact_otm(ref["u"], ref["x"])
    ref["iv"] = D.implied_vol_unit(np.maximum(ref["u_otm"], 1e-14), ref["x"], ref["tau"])
    m = (ref["u_otm"] >= D.P_MIN) & np.isfinite(ref["iv"]) & (np.abs(ref["x"]) <= D.X_MAX) & (T <= D.TAU_MAX) & (T >= D.TAU_MIN)
    return d, ref, m, (S, F, T, r, q)


def iv_from_u(u, ref):
    return D.implied_vol_unit(np.maximum(D.exact_otm(np.asarray(u, float), ref["x"]), 1e-14), ref["x"], ref["tau"])


def one(path, eta, state0, v_lo, v_hi):
    P = D._project_pricer()
    d, ref, m, (S, F, T, r, q) = load_snapshot(path)
    th = D.eta_to_theta(eta)
    sur = Ensemble([load_surrogate(CK / f"m1longema400k_hybrid_r3_s{s}.pt", "cpu") for s in (0, 1, 2)])
    n = len(ref["x"])

    def exact_u(v):
        args = D.theta_to_pricer(th, float(v[0]), float(v[1]))
        return np.atleast_1d(P.double_heston_price(S, ref["K"], T, r, *args, kind="call", q=q)) / ref["kdf"]

    def surr_u(v):
        return sur.price_normalized(ref["x"], np.full(n, float(v[0])), np.full(n, float(v[1])), ref["tau"], th)

    def rmse_of(u):
        e = 100.0 * (iv_from_u(u, ref) - ref["iv"])
        return float(np.sqrt(np.nanmean(e[m] ** 2)))

    def fit(price_fn):
        def res(v):
            e = 100.0 * (iv_from_u(price_fn(v), ref) - ref["iv"])
            return np.where(np.isfinite(e), e, 0.0)[m]
        t0 = time.time()
        r_ = least_squares(res, np.asarray(state0, float), bounds=(v_lo, v_hi), loss="soft_l1", f_scale=calib.F_SCALE, x_scale=np.maximum(v_hi - v_lo, 1e-9) * 0.05, max_nfev=120, diff_step=(float(os.environ["LIVE_DIFF_STEP"]) if os.environ.get("LIVE_DIFF_STEP") else None))
        return r_.x, time.time() - t0, int(r_.nfev)
    v_ex, t_ex, nf_ex = fit(exact_u)
    v_su, t_su, nf_su = fit(surr_u)
    e_price = np.abs(100.0 * (iv_from_u(surr_u(v_ex), ref) - iv_from_u(exact_u(v_ex), ref)))[m]
    e_price = e_price[np.isfinite(e_price)]
    return {"snapshot": Path(path).parent.name + " " + Path(path).name[:4], "n_quotes": int(m.sum()), "spot": S, "forward": F,
            "state_exact": v_ex.tolist(), "state_surrogate": v_su.tolist(),
            "fit_rmse_carry_state_no_refit": rmse_of(exact_u(state0)), "fit_rmse_exact_fit": rmse_of(exact_u(v_ex)),
            "fit_rmse_surrogate_fit_state_priced_exactly": rmse_of(exact_u(v_su)), "fit_rmse_surrogate_fit_internal": rmse_of(surr_u(v_su)),
            "price_err_mean": float(e_price.mean()), "price_err_p95": float(np.percentile(e_price, 95)), "price_err_max": float(e_price.max()),
            "time_exact_s": t_ex, "time_surrogate_s": t_su, "nfev_exact": nf_ex, "nfev_surrogate": nf_su,
            "market_mkt_iv_feed_atm": float(d["rows"][len(d["rows"]) // 2]["mkt_iv"]), "model_iv_atm_exact_fit_pts": float(100 * iv_from_u(exact_u(v_ex), ref)[np.argmin(np.abs(ref["x"]))]),
            "market_iv_atm_own_pts": float(100 * ref["iv"][np.argmin(np.abs(ref["x"]))])}


if __name__ == "__main__":
    cfg = TR.load_cfg(); dom = TR.get_domain(cfg)
    recs = pickle.load(open(D.WALK, "rb")); last = recs[-1]
    eta, state0 = np.asarray(last["eta"], float), np.asarray(last["state"], float)
    th = D.eta_to_theta(eta)
    files = [f for f in sorted(glob.glob(str(REC / "2026-10-12" / "*_NIFTY.json"))) if "1136" <= Path(f).name[:4] <= "1435"]
    print(f"structure frozen at the fit of {last['day']}; start state {state0}; {len(files)} snapshots", flush=True)
    info = {"structure_day": str(last["day"]), "state_start": state0.tolist(), "theta": th.tolist(), "structure_in_box": bool(D.in_domain(dom, eta, state0)[0]), "sigma2": float(th[6]),
            "sigma2_in_1.0_2.5": bool(1.0 <= th[6] <= 2.5)}
    rows = Parallel(n_jobs=-1)(delayed(one)(f, eta, state0, np.asarray(dom["v_lo"], float), np.asarray(dom["v_hi"], float)) for f in files)
    t = pd.DataFrame(rows)
    for c in ("state_exact", "state_surrogate"):
        t[c + "_v1"] = t[c].apply(lambda v: v[0]); t[c + "_v2"] = t[c].apply(lambda v: v[1]); t = t.drop(columns=c)
    t.to_csv(OUT / "per_snapshot.csv", index=False)
    s = {"info": info, "n_snapshots": len(t), "pooled_mean_over_snapshots": {c: float(t[c].mean()) for c in t.columns if t[c].dtype.kind == "f"}}
    s["fit_rmse_gap_surrogate_minus_exact_mean"] = float((t.fit_rmse_surrogate_fit_state_priced_exactly - t.fit_rmse_exact_fit).mean())
    s["fit_rmse_gap_surrogate_minus_exact_max"] = float((t.fit_rmse_surrogate_fit_state_priced_exactly - t.fit_rmse_exact_fit).max())
    s["state_agreement_max_abs_diff"] = {"v1": float((t.state_exact_v1 - t.state_surrogate_v1).abs().max()), "v2": float((t.state_exact_v2 - t.state_surrogate_v2).abs().max())}
    s["speedup_wall_mean"] = float((t.time_exact_s / t.time_surrogate_s).mean())
    s["rule_(i)_price_err_mean_within_0.012"] = bool(t.price_err_mean.mean() <= 0.012)
    s["rule_(ii)_fit_gap_within_0.05"] = bool(s["fit_rmse_gap_surrogate_minus_exact_max"] <= 0.05)
    json.dump(s, open(OUT / "summary.json", "w"), indent=1)
    pd.set_option("display.width", 250)
    print(t[["snapshot", "n_quotes", "fit_rmse_carry_state_no_refit", "fit_rmse_exact_fit", "fit_rmse_surrogate_fit_state_priced_exactly", "price_err_mean", "price_err_p95", "time_exact_s", "time_surrogate_s"]].round(4).to_string(index=False))
    print(json.dumps(s, indent=1)[:2500])
