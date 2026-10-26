"""Stake-size table (DESCRIPTIVE, no tuning): the baseline same-close rich/cheap signal on Rs 1,00,000 at different shares of capital per day.

    python3 scripts/exp_stake_table.py     # results/trading_reality_check/stake_table.{csv,md}

Daily return on the stake = sum(net)/sum(p0) of that day's signalled trades (as in scripts/exp_trading_ideas.py; 2% cost per side; test = 2022 onwards; no trade = 0).
Two modes: FIXED stake = share x Rs 1,00,000 every day (no compounding); COMPOUNDING stake = share x current equity.
A short option can lose more than its premium, so equity can go to zero or below: the first day equity <= 0 is reported as ruin (and the account stops).
Ignores margin, lot sizes, tax and slippage beyond the 2% cost (see README)."""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "data" / "results"
OUT = HERE / "results" / "trading_reality_check"
COST, CAP = 0.02, 100_000.0
SHARES = (0.01, 0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.33, 0.50, 1.00)


def daily_returns():
    df = pickle.load(open(RES / "trades_dhj_main_top20.pkl", "rb"))
    df["day"] = pd.to_datetime(df["day"])
    thr = json.load(open(RES / "trade_test_dhj_main_top20.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
    tst = df[(df.day >= "2022-01-01") & (np.abs(df.rich_cheap_edge) >= thr)].copy()
    tst["net"] = np.sign(tst.rich_cheap_edge) * (tst.p1 - tst.p0) - COST * (tst.p0 + tst.p1)
    g = tst.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
    allidx = pd.DatetimeIndex(sorted(df[df.day >= "2022-01-01"].day.unique()))
    return (g.net / g.prem).reindex(allidx).fillna(0.0)


def run(r, share, compound):
    eq, curve, ruin = CAP, [CAP], None
    for d, x in r.items():
        stake = share * (eq if compound else CAP)
        eq += stake * x
        curve.append(eq)
        if eq <= 0:
            ruin = d
            break
    curve = np.array(curve)
    peak = np.maximum.accumulate(curve)
    return {"final_equity": eq, "profit": eq - CAP,
            "max_drawdown_pct": float(((curve - peak) / peak).min() * 100) if peak.min() > 0 else -100.0, "ruin_day": ruin}


if __name__ == "__main__":
    r = daily_returns()
    worst = float(r.min())
    rows = []
    for s in SHARES:
        for compound in (False, True):
            o = run(r, s, compound)
            rows.append({"stake_share_pct": int(round(s * 100)), "mode": "compounding" if compound else "fixed", "worst_day_pct_of_capital": s * worst * 100, **o,
                         "survives": o["ruin_day"] is None})
    t = pd.DataFrame(rows)
    t["ruin_day"] = t["ruin_day"].astype(str).str[:10].replace({"None": ""})
    t.to_csv(OUT / "stake_table.csv", index=False)
    fx = t[t["mode"] == "fixed"]; cp = t[t["mode"] == "compounding"]
    lines = [f"# Stake-size table: baseline same-close signal on Rs 1,00,000, test days 2022-26 ({len(r)} days, worst single day {worst*100:.0f}% of the stake)", "",
             "| Stake per day | Fixed: profit (Rs) | Fixed: worst day (% of capital) | Fixed: max drawdown | Compounding: final equity (Rs) | Compounding: max drawdown | Survives? |", "|---|---|---|---|---|---|---|"]
    for (_, a), (_, b) in zip(fx.iterrows(), cp.iterrows()):
        lines.append(f"| {a.stake_share_pct}% | {a.profit:,.0f} | {a.worst_day_pct_of_capital:.0f}% | {a.max_drawdown_pct:.0f}% | {b.final_equity:,.0f} | {b.max_drawdown_pct:.0f}% | "
                     f"{'yes' if a.survives else 'NO, ruin ' + a.ruin_day} / {'yes' if b.survives else 'NO, ruin ' + b.ruin_day} |")
    lines += ["", "Fixed = same rupee stake every day (no compounding); Compounding = stake is the share of current equity. Survives = equity stayed above zero (fixed / compounding).",
              "Descriptive only, one pass over the already-reported test days, nothing tuned. Ignores margin, lot sizes, tax and slippage beyond the 2% cost."]
    (OUT / "stake_table.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
