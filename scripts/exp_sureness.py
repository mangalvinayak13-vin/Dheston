"""Per-trade 'sureness' score: how sure is the model that THIS trade will pay?

    python3 scripts/exp_sureness.py

Score = predicted probability that the trade's net P&L (2% cost per side) is positive, from a logistic regression fitted on 2016-2021 ONLY with
features known at the signal time: |edge| of the signal that fired, whether the other signal agrees (same sign, both above 0.25 vol points),
the contract's days to expiry, and the option's price level relative to its ATM-ish scale (p0 / median p0 of that day's trades).
The score is mapped to 0-100 by its development-period percentile rank. Judged on 2022-01-01 on: hit rate, premium-weighted return and mean return
by score bucket (quartiles of the development-period score), for BOTH entry rules (same close; one day later) and both signals, option only.
A useful score must separate good from bad trades in the TEST period; if the buckets are not ordered, the score is reported as not informative.
Output: results/sureness/ (tables + README written by hand after reading them).
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "data" / "results"
OUT = HERE / "results" / "sureness"
OUT.mkdir(parents=True, exist_ok=True)
COST = 0.02


def logit_fit(X, y, l2=1.0, it=50):
    X1 = np.c_[np.ones(len(X)), X]
    w = np.zeros(X1.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X1 @ w))
        g = X1.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = (X1 * (p * (1 - p))[:, None]).T @ X1 + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)])
        w -= np.linalg.solve(H, g)
    return w


def predict(w, X):
    return 1 / (1 + np.exp(-(np.c_[np.ones(len(X)), X] @ w)))


rows = []
for lag in ("", "_lag1"):
    df = pickle.load(open(RES / f"trades_dhj_main_top20{lag}.pkl", "rb"))
    df["day"] = pd.to_datetime(df["day"])
    for sig, other in (("rich_cheap_edge", "forecast_edge"), ("forecast_edge", "rich_cheap_edge")):
        d = df.copy()
        d["net"] = np.sign(d[sig]) * (d.p1 - d.p0) - COST * (d.p0 + d.p1)
        d["ret"] = d.net / d.p0
        d["win"] = (d.net > 0).astype(float)
        d["abs_edge"] = np.abs(d[sig])
        d["agree"] = ((np.sign(d[sig]) == np.sign(d[other])) & (np.abs(d[other]) >= 0.25)).astype(float)
        d["rel_p0"] = d.p0 / d.groupby("day").p0.transform("median")
        d["log_rel_p0"] = np.log(d.rel_p0.clip(0.05, 20))
        d["log_T"] = np.log(d.T_days.clip(1, 90))
        d["log_edge"] = np.log1p(d.abs_edge)
        feats = ["log_edge", "agree", "log_T", "log_rel_p0"]
        dev, test = d[d.day < "2022-01-01"], d[d.day >= "2022-01-01"].copy()
        mu, sd = dev[feats].mean(), dev[feats].std()
        w = logit_fit(((dev[feats] - mu) / sd).values, dev.win.values)
        s_dev = predict(w, ((dev[feats] - mu) / sd).values)
        test["score"] = predict(w, ((test[feats] - mu) / sd).values)
        cuts = np.quantile(s_dev, [0.25, 0.5, 0.75])
        test["bucket"] = np.digitize(test.score, cuts)
        test["score100"] = np.searchsorted(np.sort(s_dev), test.score) / len(s_dev) * 100
        print(f"== entry {'next-day' if lag else 'same close'} | signal {sig} | weights (standardised): " + ", ".join(f"{f} {v:+.2f}" for f, v in zip(feats, w[1:])))
        for b, g in test.groupby("bucket"):
            r = {"entry": "next-day" if lag else "same close", "signal": sig, "bucket": int(b), "n": len(g), "hit_rate_per_100": 100 * g.win.mean(),
                 "premium_weighted_return_pct": 100 * g.net.sum() / g.p0.sum(), "median_trade_pct": 100 * g.ret.median(), "mean_score100": g.score100.mean()}
            rows.append(r)
            print(f"  bucket {b} (3 = most sure) n={r['n']:5d} score~{r['mean_score100']:4.0f} hit/100={r['hit_rate_per_100']:5.1f} premium-weighted={r['premium_weighted_return_pct']:+6.1f}% median trade={r['median_trade_pct']:+6.1f}%")
pd.DataFrame(rows).to_csv(OUT / "buckets_test.csv", index=False)
