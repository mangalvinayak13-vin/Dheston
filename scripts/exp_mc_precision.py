"""Monte Carlo precision check: does the independent Monte Carlo agree with the exact COS price when run with MANY more paths?

    python3 scripts/exp_mc_precision.py [--batches 10 --pairs 500000]       # writes results/mc_precision/

The earlier cross-check (tests/test_pricer_cross.py, results/pricer_validation) used 100,000-200,000 antithetic pairs, enough to catch gross
errors but blind to effects below about 0.1% of an at-the-money price. Here every case is priced with batches x pairs (default 5,000,000)
antithetic pairs with the control variate, in independent batches (distinct seeds), and compared with dh2.cos. Parameters are the calibrated
diffusion Double Heston parameters of 8 real days spread over the ten years (including March 2020); strikes -15%..+15% of the forward;
maturities 7, 30 and 90 days. Reports the difference in price, in units of the standard error (z) and relative to the price.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import pickle
from dh2 import calib, cos, mc, struct as ST

OUT = HERE / "results" / "mc_precision"
PROG = HERE / "logs" / "progress" / "mcprec_00.json"
LOGK = [-0.15, -0.08, -0.03, 0.0, 0.03, 0.08, 0.15]
TAU_DAYS = [7, 30, 90]
DAYS = ["2016-12-15", "2018-02-06", "2019-06-10", "2020-03-24", "2021-08-20", "2022-06-16", "2024-04-04", "2026-03-27"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batches", type=int, default=10)
    ap.add_argument("--pairs", type=int, default=500_000)
    a = ap.parse_args()
    walk = {str(r["day"]): r for r in pickle.load(open(HERE / "data" / "results" / "walk_dh_main.pkl", "rb"))}
    avail = sorted(walk)
    days = [min(avail, key=lambda d: abs(pd.Timestamp(d) - pd.Timestamp(t))) for t in DAYS]
    K = 100.0 * np.exp(np.array(LOGK))
    rows, done = [], 0
    total = len(days) * len(TAU_DAYS) * a.batches
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for d in days:
        r = walk[d]
        x = calib.to_phys("dh", ST.assemble("dh", r["eta"], r["state"]))
        for td in TAU_DAYS:
            T = td / 365.0
            px_cos = cos.cos_price(x, 100.0, K, T, 1.0, "call")
            means, ses = [], []
            for b in range(a.batches):
                p, se, _ = mc.mc_price(x, 100.0, K, T, 1.0, "call", n_pairs=a.pairs, seed=7_000_000 + 1000 * b + td, control_variate=True)
                means.append(np.asarray(p, float)); ses.append(np.asarray(se, float))
                done += 1
                PROG.parent.mkdir(parents=True, exist_ok=True)
                PROG.write_text(json.dumps({"done": done, "total": total}))
            m, se = np.mean(means, axis=0), np.sqrt(np.sum(np.square(ses), axis=0)) / a.batches
            for i, lk in enumerate(LOGK):
                rows.append({"day": d, "tau_days": td, "log_k": lk, "cos_price": float(px_cos[i]), "mc_price": float(m[i]), "mc_se": float(se[i]),
                             "diff": float(m[i] - px_cos[i]), "z": float((m[i] - px_cos[i]) / se[i]) if se[i] > 0 else float("nan"),
                             "rel_diff": float((m[i] - px_cos[i]) / px_cos[i]) if px_cos[i] > 0 else float("nan"), "rel_se": float(se[i] / px_cos[i]) if px_cos[i] > 0 else float("nan")})
            pd.DataFrame(rows).to_csv(OUT / "cases.csv", index=False)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "cases.csv", index=False)
    sc = df[df.cos_price >= 0.01]            # forward = 100: a price below 0.01 is a tail event Monte Carlo cannot resolve (zero payoff in almost every path)
    s = {"cases_total": len(df), "cases_scored": len(sc), "rule": "scored only where the COS price >= 0.01 (forward = 100)", "pairs_per_case": a.batches * a.pairs,
         "max_abs_z": float(sc.z.abs().max()), "mean_abs_z": float(sc.z.abs().mean()), "share_inside_99pct": float((sc.z.abs() < 2.576).mean()),
         "max_abs_rel_diff": float(sc.rel_diff.abs().max()), "median_rel_se": float(sc.rel_se.median()), "median_abs_rel_diff": float(sc.rel_diff.abs().median()),
         "minutes": (time.time() - t0) / 60}
    (OUT / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
