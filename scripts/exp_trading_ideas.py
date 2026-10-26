"""Three pre-registered trading ideas (see results/trading_reality_check/PREREG2.md). Run once. CPU only.   python3 scripts/exp_trading_ideas.py"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "data" / "results"
OUT = HERE / "results" / "trading_reality_check"
COST, BOOT, BLOCK, LUCK = 0.02, 5000, 10, 1000
rng = np.random.default_rng(0)


def stationary_idx(n, block):
    p = 1.0 / block
    idx = np.empty(n, dtype=int)
    idx[0] = rng.integers(n)
    u, r = rng.random(n), rng.integers(n, size=n)
    for t in range(1, n):
        idx[t] = r[t] if u[t] < p else (idx[t - 1] + 1) % n
    return idx


def daily(d, direction):
    d = d.assign(net=direction * (d.p1 - d.p0) - COST * (d.p0 + d.p1))
    g = d.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
    return g.net / g.prem


def ret(x):
    return daily(x, np.sign(x["rich_cheap_edge"])) if len(x) else pd.Series(dtype=float)


def run(lag):
    df = pickle.load(open(RES / f"trades_dhj_main_top20{lag}.pkl", "rb"))
    df["day"] = pd.to_datetime(df["day"])
    js = json.load(open(RES / f"trade_test_dhj_main_top20{lag}.json"))
    thr_rc = js["rich_cheap_edge / plain"]["threshold_vol_points"]
    thr_fc = js["forecast_edge / plain"]["threshold_vol_points"]
    dev, tst = df[df.day < "2022-01-01"], df[df.day >= "2022-01-01"]
    idx = pd.DatetimeIndex(sorted(tst.day.unique()))
    didx = pd.DatetimeIndex(sorted(dev.day.unique()))

    def base(x):
        return x[np.abs(x.rich_cheap_edge) >= thr_rc]

    def mean_dev(x):
        return ret(x).reindex(didx).fillna(0).mean()

    bd = base(dev)
    tmax = max((15, 30, 60), key=lambda T: mean_dev(bd[bd.T_days <= T]))
    pmin = max((2, 5, 10, 20), key=lambda P: mean_dev(bd[bd.p0 >= P]))
    b = base(tst)
    agree = tst[(np.sign(tst.forecast_edge) == np.sign(tst.rich_cheap_edge)) & (np.abs(tst.rich_cheap_edge) >= thr_rc) & (np.abs(tst.forecast_edge) >= thr_fc)]
    sets = {"B baseline (rich/cheap, option only)": b, f"H horizon-matched (T_days<={tmax})": b[b.T_days <= tmax],
            "M memory agreement": agree, f"N noise filter (p0>={pmin})": b[b.p0 >= pmin]}
    R = pd.DataFrame({k: ret(v) for k, v in sets.items()}).reindex(idx).fillna(0.0)
    pools = {k: g for k, g in tst.groupby("day")}
    luck = {}
    for name, s in sets.items():
        sim = np.zeros(LUCK)
        for day, nk in s.groupby("day").size().items():
            g = pools[day]
            p0, p1 = g.p0.values, g.p1.values
            m = min(nk, len(g))
            pick = np.argsort(rng.random((LUCK, len(g))), axis=1)[:, :m]
            sgn = rng.choice([-1.0, 1.0], size=(LUCK, m))
            net = sgn * (p1[pick] - p0[pick]) - COST * (p0[pick] + p1[pick])
            sim += net.sum(1) / p0[pick].sum(1)
        luck[name] = sim / len(idx)
    n = len(R)
    B = R.iloc[:, 0].values
    rows = []
    for j, name in enumerate(R.columns):
        x = R.values[:, j]
        mu = x.mean()
        row = {"entry": "next-day" if lag else "same close", "variant": name, "trades": int(len(sets[name])), "mean_daily_return_pct": 100 * mu,
               "daily_sd_pct": 100 * x.std(ddof=1), "luck_mean_pct": 100 * float(luck[name].mean()), "luck_p": float((luck[name] >= mu).mean())}
        if j:
            dlt = x - B
            c = dlt - dlt.mean()
            bs = np.array([c[stationary_idx(n, BLOCK)].mean() for _ in range(BOOT)])
            row["diff_vs_B_pct"] = 100 * dlt.mean()
            row["diff_lower98.3_pct"] = 100 * (dlt.mean() - np.percentile(bs, 98.3))
            row["pass_a"] = bool(mu > B.mean())
            row["pass_b"] = bool(row["diff_lower98.3_pct"] > 0)
            row["pass_c"] = bool(row["luck_p"] < 0.05)
            row["success"] = row["pass_a"] and row["pass_b"] and row["pass_c"]
        rows.append(row)
    S, pl = 5000.0, []
    for name in R.columns:
        r = R[name]
        pnl = S * r
        ys = pnl.groupby(pnl.index.year).sum()
        bt = np.array([S * r.values[rng.integers(n, size=n)].sum() for _ in range(2000)])
        lo, hi = np.percentile(bt, [2.5, 97.5])
        pl.append({"entry": "next-day" if lag else "same close", "variant": name, **{str(y): round(float(v)) for y, v in ys.items()},
                   "total_5yr": round(float(pnl.sum())), "ci_lo": round(float(lo)), "ci_hi": round(float(hi))})
    return rows, pl, {"tmax": tmax, "pmin": pmin, "thr_rc": thr_rc, "thr_fc": thr_fc}


if __name__ == "__main__":
    allr, allp, sels = [], [], {}
    for lag in ("", "_lag1"):
        r, p, s = run(lag)
        allr += r
        allp += p
        sels["next-day" if lag else "same close"] = s
    t = pd.DataFrame(allr)
    t.to_csv(OUT / "ideas2_results.csv", index=False)
    pd.DataFrame(allp).to_csv(OUT / "ideas2_pnl_rs1lakh.csv", index=False)
    json.dump(sels, open(OUT / "ideas2_selected.json", "w"), indent=1)
    pd.set_option("display.width", 250)
    print(t.round(3).to_string())
    print(pd.DataFrame(allp).to_string())
    print(sels)
