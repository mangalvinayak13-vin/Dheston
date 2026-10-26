"""Rs 1,00,000 backtest picture (DESCRIPTIVE): equity curves of the baseline same-close rich/cheap signal over ALL days (development 2016-21 and test 2022-26), no hiding.
    python3 scripts/exp_backtest_curve.py   # results/trading_reality_check/backtest_1lakh.{png,csv,md}
A = fixed Rs 5,000 a day (5% of capital), nothing compounded or banked.   B = Rs 5,000 pot, 70% of each winning day's profit banked in the reserve, reserve tops the pot up to Rs 5,000 after a loss
(a ruined account, reserve exhausted, stops).  2% cost each side, notional stake: no margin, lot sizes, tax or slippage beyond that."""
import json
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from exp_stake_table import CAP, COST, OUT, RES

if __name__ == "__main__":
    df = pickle.load(open(RES / "trades_dhj_main_top20.pkl", "rb")); df["day"] = pd.to_datetime(df["day"])
    thr = json.load(open(RES / "trade_test_dhj_main_top20.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
    t = df[np.abs(df.rich_cheap_edge) >= thr].copy()
    t["net"] = np.sign(t.rich_cheap_edge) * (t.p1 - t.p0) - COST * (t.p0 + t.p1)
    g = t.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
    r = (g.net / g.prem).reindex(pd.DatetimeIndex(sorted(df.day.unique()))).fillna(0.0)
    base, bank = 5000.0, 0.70
    a = CAP + (base * r).cumsum()
    pot, reserve, b, ruin = base, CAP - base, [], None
    for d, x in r.items():
        if ruin is not None:
            b.append(np.nan); continue
        gain = pot * x; pot += gain
        if gain > 0:
            pot -= bank * gain; reserve += bank * gain
        if pot < base:
            draw = base - pot
            if draw > reserve:
                ruin = d; b.append(0.0); continue
            reserve -= draw; pot = base
        b.append(pot + reserve)
    b = pd.Series(b, index=r.index)
    out = pd.DataFrame({"A_fixed_5000_a_day": a, "B_pot5000_bank70": b, "daily_return_on_stake": r}); out.to_csv(OUT / "backtest_1lakh.csv")
    yr = pd.DataFrame({"A: P&L in the year (Rs)": (base * r).groupby(r.index.year).sum().round(0),
                       "B: equity at year end (Rs)": b.groupby(b.index.year).last().round(0)})
    yr.index.name = "year"
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=130)
    ax.plot(a.index, a / 1e5, color="#1f77b4", lw=1.8, label="A: fixed Rs 5,000 a day (no compounding)")
    ax.plot(b.index, b / 1e5, color="#2ca02c", lw=1.8, label="B: Rs 5,000 pot, 70% of each winning day's profit banked")
    if ruin is not None:
        ax.plot([ruin], [0], "x", color="#d62728", ms=11, mew=2.5); ax.annotate(f"B ruined {str(ruin)[:10]}", (ruin, 0), textcoords="offset points", xytext=(8, 8), fontsize=8, color="#d62728")
    ax.axhline(1.0, color="grey", ls="--", lw=1); ax.text(a.index[5], 1.04, "start: Rs 1 lakh", fontsize=8, color="grey")
    ax.axvline(pd.Timestamp("2022-01-01"), color="black", ls=":", lw=1.2); ax.text(pd.Timestamp("2022-02-01"), ax.get_ylim()[1] * 0.93, "test period starts", fontsize=8)
    ax.text(pd.Timestamp("2018-01-01"), ax.get_ylim()[1] * 0.93, "development years", fontsize=8)
    ax.set_ylabel("account value (Rs lakh)"); ax.set_title("Rs 1 lakh backtest: baseline same-close signal on NIFTY options, 2016-2026, 2% cost each side", fontsize=10); ax.grid(alpha=.3); ax.legend(loc="upper left", fontsize=8)
    fig.text(0.01, 0.01, "Notional stake: ignores margin, lot sizes, tax and slippage beyond the 2% cost. The signal lost money in 2016-21 and earned in 2022-26. Not a validated strategy.", fontsize=7, color="grey")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "backtest_1lakh.png")
    md = ["# Rs 1 lakh backtest by year (same-close baseline signal, 2% cost each side)", "", "| Year | A: P&L in the year (Rs) | B: account at year end (Rs) |", "|---|---|---|"]
    for y, row in yr.iterrows():
        md.append(f"| {y} | {row.iloc[0]:,.0f} | {'ruined' if pd.isna(row.iloc[1]) else f'{row.iloc[1]:,.0f}'} |")
    md += ["", f"A ends at Rs {a.iloc[-1]:,.0f}; B " + (f"is ruined on {str(ruin)[:10]}." if ruin is not None else f"ends at Rs {b.iloc[-1]:,.0f}."), "Notional stake; descriptive, one pass."]
    (OUT / "backtest_1lakh.md").write_text("\n".join(md) + "\n"); print("\n".join(md))
