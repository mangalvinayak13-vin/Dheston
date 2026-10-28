"""Does the trading edge survive data snooping?  White's Reality Check (stationary bootstrap) over every strategy variant that was tried.

    python3 scripts/exp_reality_check.py

Variants = 2 signals (rich/cheap, forecast) x 2 ways of holding (plain, hedged) x the two entry rules (same close, one day later),
each at the thresholds chosen on 2016-2021, scored on 2022-01-01 onwards at 2% cost per side. A variant's daily return on the stake = the day's
premium-weighted net return (sum of net / sum of premium); a day with no signalled trade earns 0.
Null hypothesis: no variant has a positive mean return. The statistic is the best variant's sqrt(n) x mean; its null distribution comes from a
stationary bootstrap (mean block 10 days) of the demeaned daily returns, so the p-value accounts for having looked at all variants.
Reported twice: over the same-close variants only and over all variants. Output: results/trading_reality_check/ (table + headline.json).
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "data" / "results"
OUT = HERE / "results" / "trading_reality_check"
OUT.mkdir(parents=True, exist_ok=True)
COST = 0.02
BOOT = 5000
BLOCK = 10
rng = np.random.default_rng(0)

series = {}
for lag in ("", "_lag1"):
    df = pickle.load(open(RES / f"trades_dhj_main_top20{lag}.pkl", "rb"))
    js = json.load(open(RES / f"trade_test_dhj_main_top20{lag}.json"))
    df["day"] = pd.to_datetime(df["day"])
    for signal in ("rich_cheap_edge", "forecast_edge"):
        for hedged in (False, True):
            thr = js[f"{signal} / {'hedged' if hedged else 'plain'}"]["threshold_vol_points"]
            d = df[(df.day >= "2022-01-01") & (np.abs(df[signal]) >= thr)].copy()
            gross = (d.p1 - d.p0) - (d.dF * d.dFwd if hedged else 0.0)
            d["net"] = np.sign(d[signal]) * gross - COST * (d.p0 + d.p1)
            g = d.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
            series[f"{signal.replace('_edge','')} / {'hedged' if hedged else 'plain'} / {'next-day entry' if lag else 'same close'}"] = g.net / g.prem

R = pd.DataFrame(series).sort_index().fillna(0.0)
days = R.index
n = len(R)


def stationary_idx(n, block):
    p = 1.0 / block
    idx = np.empty(n, dtype=int)
    idx[0] = rng.integers(n)
    for t in range(1, n):
        idx[t] = rng.integers(n) if rng.random() < p else (idx[t - 1] + 1) % n
    return idx


def reality_check(M):
    mu = M.mean(axis=0)
    stat = np.sqrt(len(M)) * mu.max()
    C = M - mu
    null = np.empty(BOOT)
    for b in range(BOOT):
        null[b] = np.sqrt(len(M)) * C[stationary_idx(len(M), BLOCK)].mean(axis=0).max()
    return stat, float((null >= stat).mean()), mu


rows = []
for name, cols in (("same-close variants only (4)", [c for c in R.columns if c.endswith("same close")]),
                   ("all variants (8)", list(R.columns))):
    stat, p, mu = reality_check(R[cols].values)
    best = cols[int(np.argmax(mu))]
    rows.append({"set": name, "best_variant": best, "best_mean_daily_return_pct": 100 * float(mu.max()), "statistic": float(stat), "p_value": p})
tab = pd.DataFrame(rows)
per = pd.DataFrame({"mean_daily_return_pct": 100 * R.mean(), "daily_sd_pct": 100 * R.std(), "sharpe_annualised": np.sqrt(252) * R.mean() / R.std(), "days": n})
per.to_csv(OUT / "per_variant.csv")
tab.to_csv(OUT / "reality_check.csv", index=False)
json.dump({"reality_check": rows, "n_days": n, "cost_per_side": COST, "bootstrap": BOOT, "mean_block_days": BLOCK}, open(OUT / "headline.json", "w"), indent=1)
print(per.round(3).to_string())
print()
print(tab.round(4).to_string())
