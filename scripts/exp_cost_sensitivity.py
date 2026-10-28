"""Cost sensitivity (see results/cost_sensitivity/PREREG.md): python3 scripts/exp_cost_sensitivity.py -> results/cost_sensitivity/{table.csv,README.md}"""
import json, pickle
import numpy as np, pandas as pd
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]; RES = HERE / "data" / "results"; OUT = HERE / "results" / "cost_sensitivity"
COSTS = (0.0, 0.01, 0.02, 0.03, 0.05, 0.07); STAKE = 5000.0

def daily(sfx, cost):
    df = pickle.load(open(RES / f"trades_dhj_main{sfx}.pkl", "rb")); df["day"] = pd.to_datetime(df["day"])
    thr = json.load(open(RES / f"trade_test_dhj_main{sfx}.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
    idx = pd.DatetimeIndex(sorted(df.day.unique()))
    t = df[np.abs(df.rich_cheap_edge) >= thr].copy(); t["net"] = np.sign(t.rich_cheap_edge) * (t.p1 - t.p0) - cost * (t.p0 + t.p1)
    g = t.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
    return (g.net / g.prem).reindex(idx).fillna(0.0)

def boot(x, n=3000, block=10, seed=0):
    rng = np.random.default_rng(seed); m = len(x); out = []
    for _ in range(n):
        idx = []
        while len(idx) < m:
            s = rng.integers(0, m); idx += list(range(s, min(s + block, m)))
        out.append(STAKE * x[idx[:m]].sum())
    return np.percentile(out, [2.5, 97.5])

rows = []
for name, sfx in (("same close, top 20", ""), ("same close, top 50", "_top50"), ("next day, top 20", "_lag1")):
    sfx = {"": "_top20", "_top50": "_top50", "_lag1": "_top20_lag1"}[sfx]
    for c in COSTS:
        r = daily(sfx, c); te, dv = r["2022-01-01":], r[:"2021-12-31"]
        lo, hi = boot(te.values)
        rows.append({"entry": name, "cost_per_side_pct": 100 * c, "test_mean_daily_pct": 100 * te.mean(), "test_total_rs": STAKE * te.sum(), "test_ci_lo": lo, "test_ci_hi": hi,
                     "test_share_losing_days_pct": 100 * (te[te != 0] < 0).mean(), "dev_mean_daily_pct": 100 * dv.mean(), "dev_total_rs": STAKE * dv.sum()})
t = pd.DataFrame(rows); t.to_csv(OUT / "table.csv", index=False)
L = ["# Cost sensitivity (descriptive, fixed grid, nothing tuned; stake Rs 5,000 a day, test = 2022 onwards)", "",
     "| Entry | Cost per side | Test mean daily return | Test total (Rs) | 95% interval (Rs) | Losing days | Development mean daily return |", "|---|---|---|---|---|---|---|"]
for _, a in t.iterrows():
    L.append(f"| {a.entry} | {a.cost_per_side_pct:.0f}% | {a.test_mean_daily_pct:+.2f}% | {a.test_total_rs:,.0f} | {a.test_ci_lo:,.0f} to {a.test_ci_hi:,.0f} | {a.test_share_losing_days_pct:.0f}% | {a.dev_mean_daily_pct:+.2f}% |")
for e in t.entry.unique():
    s = t[t.entry == e].sort_values("cost_per_side_pct"); pos = s[s.test_total_rs > 0]
    rob = s[s.test_ci_lo > 0]
    be = None
    if len(pos) and len(pos) < len(s):
        a_, b_ = pos.iloc[-1], s[s.cost_per_side_pct > pos.iloc[-1].cost_per_side_pct].iloc[0]
        be = a_.cost_per_side_pct + (b_.cost_per_side_pct - a_.cost_per_side_pct) * a_.test_total_rs / (a_.test_total_rs - b_.test_total_rs)
    L.append(f"\n**{e}:** test total positive up to {pos.cost_per_side_pct.max() if len(pos) else 'none'}% per side" + (f" (break-even about {be:.1f}%)" if be else "") + f"; interval lower bound above zero up to {rob.cost_per_side_pct.max() if len(rob) else 'none'}%.")
L.append("\nNotional stake: no margin, lot sizes or tax. The threshold was chosen at a 2% cost and not re-chosen per cost.")
(OUT / "README.md").write_text("\n".join(L) + "\n"); print("\n".join(L))
