"""Tail-risk rule test, run once as pre-registered in results/tail_rule/PREREG.md.   python3 scripts/exp_tail_rule.py
Rules R1-R4 and the selection criterion are fixed in the PREREG (development years only); the chosen rule (or 'none') is scored once on the test years."""
import json
import pickle
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "data" / "results"
OUT = HERE / "results" / "tail_rule"
COST, BOOT, BLOCK, LUCK, CAP, STAKE = 0.02, 5000, 10, 1000, 100_000.0, 5000.0
DEV_END = pd.Timestamp("2022-01-01")
rng = np.random.default_rng(0)


def load(sfx):
    df = pickle.load(open(RES / f"trades_dhj_main_{sfx}.pkl", "rb")); df["day"] = pd.to_datetime(df["day"])
    thr = json.load(open(RES / f"trade_test_dhj_main_{sfx}.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
    alldays = pd.DatetimeIndex(sorted(df.day.unique()))
    t = df[np.abs(df.rich_cheap_edge) >= thr].copy()
    t["dir"] = np.sign(t.rich_cheap_edge)
    t["net"] = t["dir"] * (t.p1 - t.p0) - COST * (t.p0 + t.p1)
    t["n_day"] = t.groupby("day")["net"].transform("size")
    return t, alldays


RULES = {"R0 baseline": lambda t: t,
         "R1 skip days with <3 trades": lambda t: t[t.n_day >= 3],
         "R2 skip days with <5 trades": lambda t: t[t.n_day >= 5],
         "R3 drop trades with entry price < Rs 3": lambda t: t[t.p0 >= 3],
         "R4 no shorts on days with <3 trades": lambda t: t[(t.n_day >= 3) | (t["dir"] > 0)]}


def daily(t, alldays):
    g = t.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
    return (g.net / g.prem).reindex(alldays).fillna(0.0)


def stationary_idx(n, block):
    p = 1.0 / block
    idx = np.empty(n, dtype=int); idx[0] = rng.integers(n)
    u, r = rng.random(n), rng.integers(n, size=n)
    for k in range(1, n):
        idx[k] = r[k] if u[k] < p else (idx[k - 1] + 1) % n
    return idx


def boot_total(x):
    v = x.values; n = len(v)
    tot = np.array([STAKE * v[stationary_idx(n, BLOCK)].sum() for _ in range(BOOT)])
    return float(np.percentile(tot, 2.5)), float(np.percentile(tot, 97.5))


def luck(t_kept, alldays_test):
    """Random buy/sell with the same kept trades: distribution of the test-years mean daily return."""
    tk = t_kept[t_kept.day >= DEV_END].sort_values("day")
    days = tk.day.values; p0, p1 = tk.p0.values, tk.p1.values
    starts = np.r_[0, np.flatnonzero(days[1:] != days[:-1]) + 1]
    n_all = len(alldays_test)
    means = np.empty(LUCK)
    for i in range(LUCK):
        s = rng.choice([-1.0, 1.0], size=len(tk))
        net = s * (p1 - p0) - COST * (p0 + p1)
        dsum = np.add.reduceat(net, starts) / np.add.reduceat(p0, starts)
        means[i] = dsum.sum() / n_all
    return means


def max_drawdown_pct(eq):
    peak = np.maximum.accumulate(eq)
    return float(((eq - peak) / peak).min() * 100)


def curve(r):
    return CAP + (STAKE * r).cumsum()


def summarise(name, t, alldays):
    r = daily(RULES[name](t), alldays)
    dev, te = r[r.index < DEV_END], r[r.index >= DEV_END]
    return r, dev, te


if __name__ == "__main__":
    t20, d20 = load("top20")
    rows = []
    for name in RULES:
        r, dev, te = summarise(name, t20, d20)
        rows.append({"rule": name, "dev_mean_pct": 100 * dev.mean(), "dev_worst_day_pct": 100 * dev.min(), "dev_total_rs5000": STAKE * dev.sum(),
                     "test_mean_pct": 100 * te.mean(), "test_worst_day_pct": 100 * te.min(), "trades_kept": int(len(RULES[name](t20)))})
    sel = pd.DataFrame(rows); sel.to_csv(OUT / "selection_development_and_test_columns.csv", index=False)
    base_dev = sel.loc[0, "dev_mean_pct"]
    cand = sel.iloc[1:]
    qual = cand[(cand.dev_mean_pct > base_dev) & (cand.dev_worst_day_pct >= -200.0)]
    chosen = qual.sort_values("dev_mean_pct", ascending=False).iloc[0]["rule"] if len(qual) else None
    print("SELECTION (development years only; the test columns are not used to choose):")
    print(sel[["rule", "dev_mean_pct", "dev_worst_day_pct", "dev_total_rs5000"]].round(2).to_string(index=False))
    print("chosen rule:", chosen or "NONE (no rule qualifies)")
    res = {"chosen": chosen, "selection": sel.round(4).to_dict("records")}
    use = chosen or "R0 baseline"
    # --- score once on the test years: baseline and the chosen rule (if any) ---
    names = ["R0 baseline"] + ([chosen] if chosen else [])
    out_rows, curves, byyear = [], {}, {}
    for name in names:
        r, dev, te = summarise(name, t20, d20)
        lo, hi = boot_total(te)
        lk = luck(RULES[name](t20), te.index)
        eq = curve(r); curves[name] = eq
        byyear[name] = (STAKE * r).groupby(r.index.year).sum().round(0)
        d19 = r.loc["2019-09-19"] if pd.Timestamp("2019-09-19") in r.index else np.nan
        out_rows.append({"rule": name, "test_mean_pct": 100 * te.mean(), "test_total_rs5000": STAKE * te.sum(), "ci95_lo": lo, "ci95_hi": hi, "test_worst_day_pct": 100 * te.min(),
                         "full_worst_day_pct": 100 * r.min(), "return_on_19_sep_2019_pct": 100 * d19, "luck_mean_pct": 100 * lk.mean(), "luck_p_value": float((lk >= te.mean()).mean()),
                         "max_drawdown_pct_full_history": max_drawdown_pct(eq), "min_equity_rs": float(eq.min()), "final_equity_rs": float(eq.iloc[-1])})
    score = pd.DataFrame(out_rows); score.to_csv(OUT / "test_scoring.csv", index=False)
    pd.DataFrame(byyear).to_csv(OUT / "by_year_rs5000_pnl.csv")
    print("\nSCORING ON THE TEST YEARS (once):"); print(score.round(2).T.to_string(header=False))
    print("\nby year (Rs, 5,000/day):"); print(pd.DataFrame(byyear).to_string())
    # --- verdict by the reading rule ---
    verdict = "no rule chosen"
    if chosen:
        b, c = score.iloc[0], score.iloc[1]
        helps = (c.test_mean_pct >= b.test_mean_pct - 0.5) and (c.max_drawdown_pct_full_history > b.max_drawdown_pct_full_history)
        verdict = "helps" if helps else "does not help"
    res["verdict"] = verdict; res["score"] = score.round(4).to_dict("records")
    # --- robustness: top-50, same chosen rule, no re-selection ---
    if chosen:
        t50, d50 = load("top50"); rob = []
        for name in ("R0 baseline", chosen):
            r, dev, te = summarise(name, t50, d50)
            lo, hi = boot_total(te); eq = curve(r)
            rob.append({"rule": name, "test_mean_pct": 100 * te.mean(), "test_total_rs5000": STAKE * te.sum(), "ci95_lo": lo, "ci95_hi": hi, "full_worst_day_pct": 100 * r.min(),
                        "max_drawdown_pct_full_history": max_drawdown_pct(eq)})
        pd.DataFrame(rob).to_csv(OUT / "robustness_top50.csv", index=False); res["top50"] = pd.DataFrame(rob).round(4).to_dict("records")
        print("\nROBUSTNESS top-50 (same rule, no re-selection):"); print(pd.DataFrame(rob).round(2).T.to_string(header=False))
    print("\nVERDICT (PREREG reading rule):", verdict)
    json.dump(res, open(OUT / "result.json", "w"), indent=1, default=float)
    # --- Rs 1 lakh curve picture ---
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=130)
    for name, eq in curves.items():
        ax.plot(d20, eq / 1e5, lw=1.8, label=name + ": fixed Rs 5,000 a day")
    ax.axhline(1.0, color="grey", ls="--", lw=1); ax.axhline(0.0, color="#d62728", ls=":", lw=1)
    ax.axvline(DEV_END, color="black", ls=":", lw=1.2); ax.text(DEV_END, ax.get_ylim()[1] * 0.93, " test years start", fontsize=8)
    ax.set_ylabel("account value (Rs lakh)"); ax.legend(loc="upper left", fontsize=8); ax.grid(alpha=.3)
    ax.set_title("Tail-risk rule test: Rs 1 lakh, fixed Rs 5,000 a day, 2016-2026, 2% cost each side", fontsize=10)
    fig.text(0.01, 0.01, "Notional stake: no margin, lot sizes, tax or slippage beyond the 2% cost. Rule chosen on development years only (PREREG.md).", fontsize=7, color="grey")
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "equity_rs1lakh_tail_rule.png")
