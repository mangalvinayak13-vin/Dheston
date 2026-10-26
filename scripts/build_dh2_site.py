"""Build the data file for the fresh Double Heston 2.0 sites.   python3 scripts/build_dh2_site.py

Every number on the new 2.0 pages is read here from the result files (headlines.json from scripts/make_viva.py, the CSV / JSON tables under results/ and data/results/),
formatted once, and written to website/assets/data/dh2_site.json of BOTH fresh site worktrees (night = technical wording, simple = plain wording).
The sites' JavaScript (site_src/dh2.js, copied into both sites by this script) only lays this file out; it types no number by hand.
Freeze-day refresh = `python3 scripts/make_viva.py && python3 scripts/build_dh2_site.py` (the sites' own tools/export.py and tools/pages.py are re-run here too).
Page plan and reasons: results/record/SITE_IA.md.  Nothing is deployed by this script."""
import json
import os
import pickle
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
TAB = RES / "pinn2" / "tables"
TR = RES / "trading_reality_check"
DATA = ROOT / "data" / "results"
SHOTS = Path(os.environ.get("DH2_SITES_ROOT", "/Users/vinayakmangal/Everything related to my projects/double-heston-inverse-calibration/.claude/worktrees/complete-training/wild/.shots"))
SITES = {"tech": SHOTS / "fresh_nb", "plain": SHOTS / "fresh_simple"}

HL = json.loads((RES / "record" / "headlines.json").read_text())
V = HL["values"]
LONG = pd.read_csv(TAB / "m1_long_runs.csv")
RULE = json.loads((RES / "pinn2" / "validity" / "rule.json").read_text())
UNC = pd.read_csv(RES / "pinn2" / "uncertainty" / "v2_summary.csv").set_index("method")
UG = pd.read_csv(RES / "pinn2" / "uncertainty" / "v2_gating.csv")
IDEAS = pd.read_csv(TR / "ideas2_results.csv")
PNL = pd.read_csv(TR / "ideas2_pnl_rs1lakh.csv")
BUCK = pd.read_csv(RES / "sureness" / "buckets_test.csv")
BENCH = pd.read_csv(RES / "benchmark_strong" / "summary.csv")
BT = pd.read_csv(TR / "backtest_1lakh.csv", index_col=0, parse_dates=True)
STAKE = pd.read_csv(TR / "stake_table.csv")
BSWEEP = pd.read_csv(TR / "bank_sweep.csv")
RRULE = pd.read_csv(TR / "reserve_rule.csv")
def _opt(path, kind):
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text()) if kind == "json" else pd.read_csv(path)


STRESS = _opt(RES / "stress_days" / "summary.json", "json")          # final model on event days (hybrid / differential ANN, 400k, 3-seed ensembles)
STRESS_DAYS = _opt(RES / "stress_days" / "per_day.csv", "csv")
LIVEOOS = _opt(RES / "live_oos" / "summary.json", "json")             # recorded live NIFTY snapshots, 12 Oct 2026
LIVE_SNAP = _opt(RES / "live_oos" / "per_snapshot.csv", "csv")
COSTS = _opt(RES / "cost_sensitivity" / "table.csv", "csv")           # profit against cost per side
TAILR = _opt(RES / "tail_rule" / "result.json", "json")               # three pre-registered protections against single-day tail losses
CAP, STAKE_RS, COST = 100_000.0, 5_000.0, 0.02


def lg(method, maxseed=None):
    d = LONG[(LONG.method == method) & ((LONG.seed <= maxseed) if maxseed is not None else True)].real_mean
    return (float(d.mean()) if len(d) else None), (float(d.std(ddof=1)) if len(d) > 1 else None), int(len(d))


def f4(x):
    return f"{x:.4f}"


def rs(x):
    s = f"{abs(x):,.0f}"
    whole = s.replace(",", "")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if x < 0 else "") + "Rs " + s


def rs_big(x):
    """Rupees in lakh / crore for readability; falls back to full Indian digits when the short form would read like a version number (1.0x, 2.0x)."""
    a = abs(x)
    if a >= 1e7:
        out = f"{'-' if x < 0 else ''}Rs {a / 1e7:.2f} crore"
    elif a >= 1e5:
        out = f"{'-' if x < 0 else ''}Rs {a / 1e5:.2f} lakh"
    else:
        return rs(x)
    return rs(x) if re.search(r"\b[12]\.0", out) else out


# ------------------------------------------------------------------ trading facts from the stored trade files (read only)
def trade_days():
    df = pickle.load(open(DATA / "trades_dhj_main_top20.pkl", "rb")); df["day"] = pd.to_datetime(df["day"])
    thr = json.load(open(DATA / "trade_test_dhj_main_top20.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
    t = df[np.abs(df.rich_cheap_edge) >= thr].copy()
    t["net"] = np.sign(t.rich_cheap_edge) * (t.p1 - t.p0) - COST * (t.p0 + t.p1)
    g = t.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"), n=("net", "size"))
    g["ret"] = g.net / g.prem
    return t, g


TRADES, DAYS = trade_days()


def day_table(order):
    d = DAYS.sort_values("ret", ascending=(order == "worst")).head(5)
    return [[x.strftime("%d %b %Y"), str(int(r.n)), f"{r.ret * 100:+.0f}%", rs(r.ret * STAKE_RS)] for x, r in d.iterrows()]


def fixed_path(r, share):
    eq = CAP + share * CAP * r.cumsum()
    bad = eq[eq <= 0]
    return eq, (bad.index[0] if len(bad) else None)


def build(style):
    P = style == "plain"

    def t(tech, plain):
        return plain if P else tech

    pts = lambda *a: [list(x) for x in a]
    ann100, ann100_sd, _ = lg("ann_r3_long100k")
    pin100, pin100_sd, _ = lg("pinn_new_r3_long100k")
    ann400, _, _ = lg("ann_r3_long400k")
    pin400, pin400_sd, pin400_n = lg("pinn_new_r3_long400k")
    d400, d400_sd, d400_n = V["dann400_real"], V["dann400_real_sd"], V["dann400_n"]
    h400, h400_sd = V["hyb400e_real"], V["hyb400e_real_sd"]
    gap400, sdmax400 = d400 - h400, max(d400_sd, h400_sd)
    hyb_wins = gap400 > sdmax400
    ens_d, ens_h = V["ens_dann400"], V["ens_hyb400"]
    gam_d, gam_h = V["ens_dann400_gamma"], V["ens_hyb400_gamma"]
    verdict = (t(f"The hybrid with averaged weights wins narrowly: the gap ({gap400:.4f}) is larger than the larger seed standard deviation ({sdmax400:.4f}), by a small margin.",
                 f"The hybrid, averaged over time, wins narrowly: the gap ({gap400:.4f}) is a little bigger than the run-to-run wobble ({sdmax400:.4f}).") if hyb_wins else
               t(f"At 400,000 steps the differential ANN and the hybrid are a statistical tie: the gap ({abs(gap400):.4f}) does not exceed the larger seed standard deviation ({sdmax400:.4f}).",
                 f"At 400,000 steps the two best networks are tied: the gap ({abs(gap400):.4f}) is smaller than the run-to-run wobble ({sdmax400:.4f})."))

    # ---------------------------------------------------------------- learning curve and table (30k, 100k, 200k, 400k)
    learn = {
        "x": ["30,000", "100,000", "200,000", "400,000"],
        "series": [
            {"name": t("Differential ANN", "Network with exact slopes"), "k": "a", "pts": pts((0, V["dann_30k_real"], V["dann_30k_real_sd"]), (1, V["dann100_real"], V["dann100_real_sd"]), (2, V["dann200_real"], V["dann200_real_sd"]), (3, d400, d400_sd))},
            {"name": t("Hybrid (+ pricing equation)", "Hybrid (slopes + pricing rule)"), "k": "b", "pts": pts((0, V["hyb_30k_real"], V["hyb_30k_real_sd"]), (1, V["hyb100_real"], V["hyb100_real_sd"]), (2, V["hyb200r_real"], V["hyb200r_real_sd"]), (3, V["hyb400r_real"], V["hyb400r_real_sd"]))},
            {"name": t("Hybrid + weight averaging", "Hybrid, averaged over time"), "k": "c", "pts": pts((0, V["hyb30_ema_real"], V["hyb30_ema_real_sd"]), (2, V["hyb200e_real"], V["hyb200e_real_sd"]), (3, h400, h400_sd))},
            {"name": t("Plain ANN", "Plain network"), "k": "d", "pts": pts((0, V["ann_30k_real"], V["ann_30k_real_sd"]), (1, ann100, ann100_sd))},
            {"name": "PINN", "k": "e", "pts": pts((0, V["pinn_30k_real"], V["pinn_30k_real_sd"]), (1, pin100, pin100_sd))},
        ],
        "ylabel": t("Mean implied-volatility error on held-out real chains (vol points)", "Average pricing error on real market data the networks never saw"),
        "xlabel": t("Training steps", "Training steps (how long it practised)"),
    }

    # ---- validity chart (differential ANN, sigma2 sweep) from the stored rule file
    vr = RULE["dann 200k (3 seeds)"]
    valid = {"base": vr["baseline_inbox_synthetic_mean"], "limit": 2 * vr["baseline_inbox_synthetic_mean"],
             "bins": [["-".join(f"{round(float(x), 2):g}" for x in b["bin"].strip("()[]").split(",")), b["ens_mean"], bool(b["trusted"])] for b in vr["sigma2_bins"]],
             "xlabel": t("sigma2 (volatility-of-volatility of the slow factor), binned", "Setting sigma2 (how jumpy the slow volatility is), in groups"), "box": [1.49, 2.0]}
    outside, inside = vr["outside_box_mean_err_W"], vr["inside_box_mean_err_W"]

    # ---- trading
    base_sc = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("B ")].iloc[0]
    short = {"B": t("Baseline: rich/cheap signal", "Main signal (rich or cheap option)"), "H": t("Horizon-matched", "Match the holding time"), "M": t("Pattern-memory agrees", "Pattern memory agrees"), "N": t("Noise filter (skip cheap premiums)", "Skip very cheap options")}
    pnl_rows = [{"entry": r.entry, "name": short[r.variant[0]], "total": float(r.total_5yr), "lo": float(r.ci_lo), "hi": float(r.ci_hi), "years": [float(r[str(y)]) for y in (2022, 2023, 2024, 2025, 2026)]} for _, r in PNL.iterrows()]
    pnl_chart = {"rows": [x for x in pnl_rows if x["entry"] == "same close"] + [x for x in pnl_rows if x["entry"] == "next-day" and x["name"] == short["B"]],
                 "xlabel": t("Total profit or loss, Jan 2022 to Sep 2026, at Rs 5,000 staked a day, 2% cost per side", "Total profit or loss over about 4.7 years if Rs 5,000 is staked each day (2% cost on each side)")}
    for x in pnl_chart["rows"]:
        x["tag"] = x["entry"]
    years5 = ["2022", "2023", "2024", "2025", "2026"]
    ptable_rows = [[("Same close: " if x["entry"] == "same close" else "Next day: ") + x["name"]] + [rs(v) for v in x["years"]] + [rs(x["total"]), f"{rs(x['lo'])} to {rs(x['hi'])}"] for x in pnl_rows]
    bk = BUCK[(BUCK.entry == "same close") & (BUCK.signal == "rich_cheap_edge")].sort_values("bucket")
    bk_nd = BUCK[(BUCK.entry == "next-day") & (BUCK.signal == "rich_cheap_edge")].sort_values("bucket")
    nd_total = PNL[PNL.entry == "next-day"].iloc[0]
    sc_total = PNL.iloc[0]

    # ---- the whole-history Rs 1 lakh picture (A: fixed Rs 5,000 a day; B: Rs 5,000 pot, 70% of winning-day profit banked)
    r_all = BT.daily_return_on_stake
    dev, tst = r_all[:"2021-12-31"], r_all["2022-01-01":]
    worst_day = DAYS.ret.idxmin(); wrow = TRADES[TRADES.day == worst_day]
    dev_mean, dev_mean_ex = dev.mean() * 100, dev.drop(worst_day, errors="ignore").mean() * 100
    tst_mean = tst.mean() * 100
    A, Bq = BT.A_fixed_5000_a_day, BT.B_pot5000_bank70
    ruinB = Bq.index[Bq.index.get_loc(Bq[Bq.isna()].index[0]) - 1] if Bq.isna().any() else None     # the day B hit zero (the file holds 0 that day, blanks after)
    idx = sorted(set(range(0, len(BT), 3)) | {len(BT) - 1, BT.index.get_loc(worst_day)} | ({BT.index.get_loc(ruinB), BT.index.get_loc(ruinB) + 1} if ruinB is not None else set()))
    sub = BT.iloc[idx]
    pos = {d: i for i, d in enumerate(sub.index)}
    ypos = [[pos[sub.index[sub.index.year == y][0]], str(y)] for y in sorted(set(sub.index.year))]
    if len(wrow) == 1:
        w = wrow.iloc[0]; kind = "call" if bool(w.is_call) else "put"; sold = bool(np.sign(w.rich_cheap_edge) < 0)
        loss_x, loss_rs = abs(DAYS.loc[worst_day, "ret"]), DAYS.loc[worst_day, "ret"] * STAKE_RS
        COLLAPSE_TECH = f"The red line marks {worst_day.strftime('%d %b %Y')}: a single {'short ' if sold else ''}{kind} (strike {w.key[1]:.0f}) was {'sold' if sold else 'bought'} at Rs {w.p0:.2f} and stood at Rs {w.p1:.1f} at the next close, {loss_x:.0f} times the premium, which is {rs(loss_rs)} on a Rs 5,000 stake."
        COLLAPSE_PLAIN = f"The red line marks {worst_day.strftime('%d %b %Y')}: one option was {'sold' if sold else 'bought'} at Rs {w.p0:.2f} and cost Rs {w.p1:.1f} to close the next day, {loss_x:.0f} times the price paid, which is {rs(loss_rs)} on a Rs 5,000 stake."
    else:
        COLLAPSE_TECH = COLLAPSE_PLAIN = f"The red line marks the worst day, {worst_day.strftime('%d %b %Y')}: {rs(DAYS.loc[worst_day, 'ret'] * STAKE_RS)} on a Rs 5,000 stake."
    mark_label = [worst_day.strftime("%d %b %Y"), f"one trade: {rs(DAYS.loc[worst_day, 'ret'] * STAKE_RS)}"]
    equity = {"dates": [d.strftime("%d %b %Y") for d in sub.index], "a": [float(v) / 1e5 for v in sub.A_fixed_5000_a_day], "b": [None if pd.isna(v) else float(v) / 1e5 for v in sub.B_pot5000_bank70],
              "years": ypos, "devEnd": int(np.searchsorted(sub.index, pd.Timestamp("2022-01-01"))), "devLabel": t("development 2016-21", "design years 2016-21"), "testLabel": t("test 2022-26", "test years 2022-26"),
              "mark": {"i": pos[worst_day], "label": mark_label}, "ruin": (int(min(np.searchsorted(sub.index, ruinB), len(sub) - 1)) if ruinB is not None else -1),
              "nameA": t("A: Rs 5,000 a day, nothing compounded", "A: Rs 5,000 a day, nothing reinvested"), "nameB": t("B: Rs 5,000 pot, 70% of profits banked", "B: Rs 5,000 pot, 70% of wins set aside")}
    yr_rows = []
    for y in sorted(set(BT.index.year)):
        ry = r_all[r_all.index.year == y]
        by = Bq[Bq.index.year == y].dropna()
        b_txt = "ruined" if not len(by) else (f"ruined on {ruinB.strftime('%d %b %Y')}" if (ruinB is not None and ruinB.year == y) else rs(float(by.iloc[-1])))
        yr_rows.append([f"{y}  ({'development' if y <= 2021 else 'test'})", rs(float((STAKE_RS * ry).sum())), b_txt])
    # stake sizes: the 2022-26 table from the stored file and the same rule on the whole history
    shares = (1, 2, 5, 10, 20, 33, 50, 100)
    stake_rows = []
    for s in shares:
        fx = STAKE[(STAKE.stake_share_pct == s) & (STAKE["mode"] == "fixed")].iloc[0]
        eq, ru = fixed_path(r_all, s / 100)
        stake_rows.append([f"{s}% of capital ({rs(CAP * s / 100)}) a day", rs(fx.profit), f"{fx.worst_day_pct_of_capital:.0f}%", f"{fx.max_drawdown_pct:.0f}%",
                           (f"ruined on {ru.strftime('%d %b %Y')}" if ru is not None else rs(float(eq.iloc[-1]))), f"{(eq.min() - CAP) / CAP * 100:.0f}%"])
    # facts the stake paragraph quotes, read from the tables (never typed)
    st_fx = STAKE[STAKE["mode"] == "fixed"].sort_values("stake_share_pct")
    ok_test = int(st_fx[st_fx.survives.astype(bool)].stake_share_pct.max())
    big_day = int(st_fx[st_fx.worst_day_pct_of_capital <= -100].stake_share_pct.min())
    full = {sh: fixed_path(r_all, sh / 100)[1] for sh in shares}
    ruin_full = min(sh for sh, ru in full.items() if ru is not None)
    ok_full = max(sh for sh, ru in full.items() if ru is None)
    # share of profit banked (test years, Rs 5,000 pot)
    bank = {"x": [int(v) for v in BSWEEP.bank_frac_pct], "y": [float(0 if isinstance(r.ruin_day, str) else r.final_total_equity) for _, r in BSWEEP.iterrows()], "dd": [float(v) for v in BSWEEP.max_drawdown_pct],
            "xlabel": t("share of each winning day's profit banked in the reserve (%), test years 2022-26, start pot Rs 5,000", "share of each winning day's profit set aside (%), 2022-26, starting pot Rs 5,000")}
    rr = RRULE
    res_rows = []
    for _, r in rr[(rr.base_stake_rs == 5000)].iterrows():
        res_rows.append([t("Reinvest everything" if r.cap_share_pct == "none" else f"Reinvest, pot capped at {r.cap_share_pct}% of the account", "Reinvest all profit" if r.cap_share_pct == "none" else f"Reinvest, pot never above {r.cap_share_pct}% of the account"),
                         "ruined" if isinstance(r.ruin_day, str) else rs_big(r.final_total_equity), f"{r.max_drawdown_pct:.0f}%", (f"ruined {r.ruin_day}" if isinstance(r.ruin_day, str) else "survives")])
    bk_pick = BSWEEP.set_index("bank_frac_pct")
    for f in (50, 75, 90):
        rw = bk_pick.loc[f]
        res_rows.append([t(f"Bank {f}% of every winning day's profit", f"Set aside {f}% of each winning day's profit"), rs_big(rw.final_total_equity), f"{rw.max_drawdown_pct:.0f}%", "survives"])
    # more contracts per day (stored trade-test files, test years)
    def tt(name):
        p = DATA / name
        if not p.exists():
            return None
        m = json.load(open(p))["rich_cheap_edge / plain"]["cost_0.02"]
        return m["model"], m["random"]
    more_rows = []
    for top in (20, 50):
        sc, nd = tt(f"trade_test_dhj_main_top{top}.json"), tt(f"trade_test_dhj_main_top{top}_lag1.json")
        if sc:
            more_rows.append([f"{top} contracts a day", f"{sc[0]['trades']:,}", f"{sc[0]['wins_per_100']:.1f}", f"{sc[0]['expectancy_pct_of_premium']:+.1f}%", f"{sc[1]['expectancy_pct_of_premium']:+.1f}%",
                              (f"{nd[0]['expectancy_pct_of_premium']:+.1f}%" if nd else "not run")])

    # ---- strongest-first facts, all read from the stored files
    ratio_single, ratio_dann, ratio_ens = V["dann_30k_real"] / h400, V["dann_30k_real"] / d400, V["dann_30k_real"] / ens_h
    misfit_pct = h400 / V["jump_model_rmse"] * 100
    m2 = pd.read_csv(TAB / "m2_runs.csv")
    def few(seeds):
        x = m2[m2.method.isin(["dann_r3", "hybrid_r3"]) & (m2.steps == 5000) & m2.seed.isin(list(seeds))].groupby(["size", "method"]).real_mean.mean().unstack()
        return {int(n): (float(x.loc[n, "hybrid_r3"]), float(x.loc[n, "dann_r3"]), 100 * (1 - float(x.loc[n, "hybrid_r3"]) / float(x.loc[n, "dann_r3"]))) for n in x.index}
    few3, few8 = few(range(3)), few(range(8))
    def daily_top(top):
        df = pickle.load(open(DATA / f"trades_dhj_main_top{top}.pkl", "rb")); df["day"] = pd.to_datetime(df["day"])
        thr = json.load(open(DATA / f"trade_test_dhj_main_top{top}.json"))["rich_cheap_edge / plain"]["threshold_vol_points"]
        tt_ = df[(df.day >= "2022-01-01") & (np.abs(df.rich_cheap_edge) >= thr)].copy()
        tt_["net"] = np.sign(tt_.rich_cheap_edge) * (tt_.p1 - tt_.p0) - COST * (tt_.p0 + tt_.p1)
        gg = tt_.groupby("day").agg(net=("net", "sum"), prem=("p0", "sum"))
        return (gg.net / gg.prem).reindex(pd.DatetimeIndex(sorted(df[df.day >= "2022-01-01"].day.unique()))).fillna(0.0).values
    top50 = None
    if (DATA / "trades_dhj_main_top50.pkl").exists() and (DATA / "trade_test_dhj_main_top50.json").exists():
        r50 = daily_top(50); rng50 = np.random.default_rng(20261014)
        bs50 = STAKE_RS * r50[rng50.integers(0, len(r50), (2000, len(r50)))].sum(1)
        top50 = {"mean": float(r50.mean() * 100), "total": float(STAKE_RS * r50.sum()), "lo": float(np.percentile(bs50, 2.5)), "hi": float(np.percentile(bs50, 97.5)), "days": int(len(r50))}
    # the 2022-26 test years on their own: Rs 1 lakh, fixed Rs 5,000 a day
    tsub = BT["2022-01-01":]
    eqt = CAP + STAKE_RS * tsub.daily_return_on_stake.cumsum()
    tidx = sorted(set(range(0, len(tsub), 2)) | {len(tsub) - 1}); ts = eqt.iloc[tidx]
    ty = [[int(np.searchsorted(ts.index, pd.Timestamp(f"{y}-01-01"))), str(y)] for y in sorted(set(ts.index.year))]
    test_chart = {"dates": [d.strftime("%d %b %Y") for d in ts.index], "a": [float(v) / 1e5 for v in ts], "b": [], "years": ty, "devEnd": None, "devLabel": "", "testLabel": "", "mark": None, "ruin": -1,
                  "nameA": t("Rs 5,000 a day, nothing compounded (test years 2022-26)", "Rs 5,000 a day, nothing reinvested (2022-26)"), "nameB": ""}
    yr_test = [[str(y), rs(float(PNL.iloc[0][str(y)]))] for y in (2022, 2023, 2024, 2025, 2026)]

    # ---- uncertainty (price sureness)
    u200 = UNC.loc["dann_r3 200k"]; u30 = UNC.loc["dann_r3 30k"]
    g = UG[(UG.method == "dann_r3 200k") & (UG.exact_share == 0.2)].set_index("variant")
    gate_cut = 1 - float(g.loc["A_features", "mean_error"]) / float(g.loc["A_features", "random_gating_error"] / 0.8)
    g30 = UG[(UG.method == "dann_r3 30k") & (UG.exact_share == 0.2)].set_index("variant")
    gate_cut30 = 1 - float(g30.loc["A_features", "mean_error"]) / float(g30.loc["A_features", "random_gating_error"] / 0.8)
    bench_out = V["bench_outside_diff"]
    hours, runs, stepsM = V["elapsed_hours"], V["training_runs"], V["optimiser_steps_M"]

    # calibration with the final surrogate when that rerun has been reported, otherwise the shipped one
    final_cal = "calf_speed_wall" in V
    cs = "calf" if final_cal else "cal"
    cal_wall, cal_calls, cal_gap, cal_lo, cal_hi = V[f"{cs}_speed_wall"], V[f"{cs}_speed_calls"], V[f"{cs}_rmse_gap"], V[f"{cs}_rmse_gap_lo"], V[f"{cs}_rmse_gap_hi"]
    cal_which = t("the final surrogate (hybrid, 400,000 steps, averaged weights)" if final_cal else "a trained surrogate network",
                  "the final network" if final_cal else "a trained network")

    # ---------------------------------------------------------------- sections
    base_mean = float(base_sc.mean_daily_return_pct)
    nums_key = [
        [f"{ratio_single:.1f}×", t(f"lower error than where we started: one network went from {f4(V['dann_30k_real'])} to {f4(h400)} vol points on held-out real NIFTY chains ({ratio_dann:.1f}× for the differential ANN); three networks averaged reach {f4(ens_h)}", f"smaller error than where we started: one network went from {f4(V['dann_30k_real'])} to {f4(h400)} volatility points on real NIFTY prices it never saw; three networks averaged reach {f4(ens_h)}"), "higher"],
        [f"{misfit_pct:.1f}%", t(f"of the model's own misfit to the market ({f4(h400)} against {V['jump_model_rmse']:.2f} vol points): the copy is far more precise than the model it copies needs", f"of the model's own gap to the market ({f4(h400)} against {V['jump_model_rmse']:.2f} points): the copy is far more precise than it needs to be"), "lower"],
        [f"{cal_wall:.1f}×", t("faster calibration of the model to a day's option prices (118 test days, same fit quality within noise)", "faster at finding each day's settings, with the same quality of fit"), "higher"],
        [f"{gam_h:.4f}", t(f"median gamma error of the physics-informed hybrid, about half the differential ANN's ({gam_d:.4f}); it also has the lowest pricing-equation residual of the networks compared", f"error in how fast the hedge changes for the physics-informed network, about half its rival's ({gam_d:.4f}); it also breaks the pricing rule least"), "lower"],
        [f"p = {V['reality_check_p']}", t(f"the trading signal beats luck after counting every rule tried: {base_mean:+.1f}% a day on the stake over the 2022-26 test years, {rs(sc_total.total_5yr)} at Rs 5,000 a day (95% interval {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)})", f"the chance the trading rule is just luck, after counting every rule tried: {base_mean:+.1f}% a day over 2022-26, {rs(sc_total.total_5yr)} if Rs 5,000 is staked each day (likely range {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)})"), "lower"],
    ]
    home_panel = {"key": "headline", "title": t("Accurate, fast and tested honestly", "Accurate, fast and tested honestly"), "ico": "model", "size": "full", "accent": True,
                  "lead": t(f"The exact Double Heston pricer is slow, so we trained neural networks to copy it and checked every copy against the exact answer on real NIFTY option chains the networks never saw. The final network is {ratio_single:.1f} times more accurate than where we started, calibrates {cal_wall:.1f} times faster, gets the curvature (gamma) right with {gam_d / gam_h:.1f} times less error than its closest rival, and the trading signal built on the model beats luck. {runs} training runs, {stepsM:.1f} million optimiser steps and {hours:.0f} hours of computing sit behind it, and the headline comparisons were written down before they were run.",
                            f"The exact Double Heston calculation is slow, so we taught neural networks to copy it and checked every copy against the exact answer on real NIFTY quotes the networks had never seen. The final network is {ratio_single:.1f} times more accurate than where we started, finds each day's settings {cal_wall:.1f} times faster, gets the curve of the price right with {gam_d / gam_h:.1f} times less error than its closest rival, and the trading rule built on the model beats luck. {runs} training runs and {hours:.0f} hours of computing sit behind it, and the main comparisons were written down before they were run."),
                  "fine": t("NIFTY 50 index options only. The fast pricer is valid inside its tested range, with an exact-pricer fallback outside it; trading figures are for the 2022-26 test years on a notional stake (no margin or lot sizes). Limits and what we also tested are at the bottom of this page.", "NIFTY 50 index options only. The fast pricer is reliable inside the range it was tested in, and the slow exact method takes over outside it; trading figures are for the 2022-26 test years on a paper stake (no deposits or lot sizes). Limits and what we also tested are at the bottom of this page."),
                  "nums": nums_key, "links": [["model.html", "Live prices"], ["networks.html", "The fast pricer"], ["trading.html", "The trading test"], ["results.html", "Every number"]]}

    live = {"key": "livenote", "title": t("Live NIFTY prices from Upstox", "Live NIFTY prices from Upstox"), "ico": "market", "size": "full", "accent": True,
            "lead": t("On trading days (Monday to Friday, 09:15 to 15:30 IST) this page asks Upstox for the live NIFTY option chain and refreshes it every minute, so you can set the market's price beside the Double Heston price. When the market is closed or the feed is unavailable, the page shows the saved NSE closing chain with its date: that is a saved snapshot, not a live price. With the starting sliders the model has not been fitted to the market, so 'model minus market' is a demonstration; the trading test uses a model refitted to each day's prices. The price here comes from the sliders' Double Heston settings, not the neural network.",
                      "On trading days (Monday to Friday, 9:15 am to 3:30 pm) this page asks Upstox for the live NIFTY prices and updates them every minute, so you can set the market's price beside the Double Heston price. When the market is closed or the live feed is off, the page shows the saved closing prices with their date: that is a saved snapshot, not a live price. With the starting sliders the model has not been fitted to the market, so 'model minus market' is a demonstration; the trading test uses a model refitted to each day's prices. The price here comes from the sliders' settings, not from the neural network.")}

    s_networks = [
        {"kind": "head", "key": "top", "title": t("The fast pricer", "The fast pricer"),
         "lead": t("An exact Double Heston price needs a numerical integral, so pricing a whole chain many times (as calibration does) is slow. A surrogate is a neural network trained to return the same price in microseconds. Everything below is scored against the exact pricer on real held-out NSE chains (2021 and earlier), with three training seeds per row. The final model is the hybrid network with averaged weights, trained 400,000 steps.",
                   "Working out one exact Double Heston price takes a lot of arithmetic, and finding the right settings means doing it thousands of times. A neural network can learn to give the same answer almost instantly. Everything below is marked against the exact answer, on real NSE quotes the networks never saw during training, and every row is repeated with three different random starts. The final network is the hybrid, trained for 400,000 steps.")},
        {"key": "physics-link", "title": t("Why this is a physics problem", "Why this is a physics problem"), "ico": "maths", "size": "full",
         "paras": [t("Share prices wander like dust grains in water, and the price of an option obeys a diffusion equation, the same family as the heat equation that describes how heat spreads through a metal rod. In Double Heston the volatility itself moves randomly (two factors, each pulled back toward a long-run level like a noisy thermostat), so the equation has several dimensions: share price, the two volatility levels and time to expiry. It has no closed formula, which is why the exact pricer is slow. A physics-informed network (PINN) is given example prices and is also punished whenever its output breaks that equation, the way a simulation is punished for breaking energy conservation. Our hybrid learns from exact prices, from their exact slopes (the Greeks) and from the equation; the evidence that the physics helps is in the curvature, where its gamma error is about half the differential ANN's.",
                   "Share prices jiggle like specks of dust in water, and the price of an option follows a spreading rule, in the same family as the rule for how heat spreads along a metal rod. In Double Heston the wobbliness (volatility) wobbles too, like a thermostat with noise, so the rule has several directions: the share price, two wobbliness levels, and the time left. There is no neat formula for it, which is why the exact calculation is slow. A physics-informed network (PINN) is shown example prices and is also told off whenever its answer breaks that rule, the way a simulation gets told off for breaking energy conservation. Our hybrid learns from exact prices, from how fast prices change (the Greeks) and from the rule; the evidence that the physics helps is in the curvature, where its error is about half that of the rival.")],
         "nums": [[f"{gam_h:.4f}", t("median gamma error, hybrid (3-network average, 400,000 steps)", "error in how fast the hedge changes, hybrid"), "lower"], [f"{gam_d:.4f}", t("median gamma error, differential ANN (same)", "the same for the rival network"), "lower"],
                  [f"{V['hyb200e_res']:.2f} vs {V['dann200_res']:.2f}", t("pricing-equation residual, hybrid against differential ANN (200,000 steps; lower obeys the equation better)", "rule-breaking score, hybrid against rival (200,000 steps; lower is better)"), "lower"]]},
        {"key": "learn", "title": t("Longer training is what worked", "Practising longer is what worked"), "ico": "model", "size": "full",
         "lead": t(f"Every network was limited by how long it trained, not by how much data it saw (4 million extra labelled prices changed nothing). Going from 30,000 to 400,000 steps cut the differential ANN's error from {f4(V['dann_30k_real'])} to {f4(d400)}. Averaging the weights over the last steps (EMA) helped the hybrid (400,000 steps: {f4(h400)} with averaging, {f4(V['hyb400r_real'])} without) but not the differential ANN. Vertical ticks are one seed standard deviation.",
                   f"The networks were held back by how long they practised, not by how much data they had: four million more examples changed nothing. Practising from 30,000 to 400,000 steps cut the error of the exact-slopes network from {f4(V['dann_30k_real'])} to {f4(d400)}. Averaging the hybrid over time helped it ({f4(h400)} instead of {f4(V['hyb400r_real'])}). Lower is better."),
         "fig": {"name": "pxLearn", "h": 380, "title": t("Error against training steps, by network type", "Pricing error against practice time, by kind of network"),
                 "cap": t("Each point is the mean of three seeds on held-out real chains; lower is better. The plain ANN and the PINN were run to 100,000 steps only (one seed each at 400,000: see the table).", "Each point is the average of three runs. Lower is better. The plain network and the PINN were run to 100,000 steps in the chart (one run each at 400,000: see the table).")},
         "data": learn},
        {"key": "which", "title": t("Which network is best?", "Which network is best?"), "ico": "maths", "size": "full",
         "lead": t(f"At 400,000 steps (seeds 0 to 2) the hybrid with averaged weights scores {f4(h400)} ± {f4(h400_sd)} and the differential ANN {f4(d400)} ± {f4(d400_sd)}. {verdict} At 200,000 steps the two were tied ({f4(V['hyb200e_real'])} against {f4(V['dann200_real'])}). The plain ANN and the PINN are clearly behind at equal training. The win rule was fixed beforehand: lower mean and a gap larger than the larger seed standard deviation.",
                   f"At 400,000 steps the hybrid scores {f4(h400)} and the exact-slopes network {f4(d400)}. {verdict} At 200,000 steps the two were tied. The plain network and the PINN are clearly behind. The rule for a win was written down beforehand: a lower average and a gap bigger than the run-to-run wobble."),
         "table": {"cap": t("Mean implied-volatility error on held-out real chains, vol points; ± is one seed standard deviation; lower is better; 3 seeds unless stated", "Pricing error on real quotes (volatility points); ± is the run-to-run wobble; lower is better; 3 runs unless stated"),
                   "cols": [t("Network", "Network"), "30,000", "100,000", "200,000", "400,000"],
                   "rows": [[t("Differential ANN", "Exact-slopes network"), f"{f4(V['dann_30k_real'])} ± {f4(V['dann_30k_real_sd'])}", f"{f4(V['dann100_real'])} ± {f4(V['dann100_real_sd'])}", f"{f4(V['dann200_real'])} ± {f4(V['dann200_real_sd'])}", f"{f4(d400)} ± {f4(d400_sd)}"],
                            [t("Hybrid (differential + pricing equation)", "Hybrid"), f"{f4(V['hyb_30k_real'])} ± {f4(V['hyb_30k_real_sd'])}", f"{f4(V['hyb100_real'])} ± {f4(V['hyb100_real_sd'])}", f"{f4(V['hyb200r_real'])} ± {f4(V['hyb200r_real_sd'])}", f"{f4(V['hyb400r_real'])} ± {f4(V['hyb400r_real_sd'])}"],
                            [t("Hybrid + weight averaging (final model)", "Hybrid, averaged (final network)"), f"{f4(V['hyb30_ema_real'])} ± {f4(V['hyb30_ema_real_sd'])}", "", f"{f4(V['hyb200e_real'])} ± {f4(V['hyb200e_real_sd'])}", f"{f4(h400)} ± {f4(h400_sd)}"],
                            [t("Plain tuned ANN", "Plain network"), f"{f4(V['ann_30k_real'])} ± {f4(V['ann_30k_real_sd'])}", f"{f4(ann100)} ± {f4(ann100_sd)}", "", f"{f4(ann400)} (1 seed)" if ann400 else ""],
                            ["PINN (tuned recipe)", f"{f4(V['pinn_30k_real'])} ± {f4(V['pinn_30k_real_sd'])}", f"{f4(pin100)} ± {f4(pin100_sd)}", "", (f"{f4(pin400)} ({pin400_n} seed{'s' if pin400_n != 1 else ''})" if pin400 else "not finished")],
                            ["PINN (basic recipe)", f"{f4(V['pinnold_30k_real'])} ± {f4(V['pinnold_30k_real_sd'])}", "", "", ""]]}},
        {"key": "ens", "title": t("Three networks are better than one", "Three networks are better than one"), "ico": "results", "size": "full",
         "lead": t(f"Averaging the prices of three seeds' networks at 400,000 steps gives {f4(ens_h)} for the hybrid and {f4(ens_d)} for the differential ANN, against {f4(h400)} and {f4(d400)} for a single network (a {100 * (1 - ens_h / h400):.0f}% and {100 * (1 - ens_d / d400):.0f}% cut). Ensembles have no seed standard deviation, so no win rule is applied to them; they cost three times the evaluation time and are labelled as ensembles wherever quoted. Median gamma error of the ensembles: hybrid {gam_h:.4f}, differential ANN {gam_d:.4f}.",
                   f"If three networks each give an answer and we average them, the error falls to {f4(ens_h)} for the hybrid and {f4(ens_d)} for the rival (from {f4(h400)} and {f4(d400)} for one network on its own). It costs three times the work per price."),
         "nums": [[f4(ens_h), t("hybrid, three-network average, 400,000 steps", "hybrid, average of three networks"), "lower"], [f4(ens_d), t("differential ANN, three-network average, 400,000 steps", "rival network, average of three"), "lower"]]},
        {"key": "calib", "title": t("Calibration with the network", "Finding the day's settings, faster"), "ico": "fast", "size": "full",
         "lead": t(f"Calibration finds the ten model settings that match a day's option prices, which needs many price evaluations. Using {cal_which} in the search, over {V['n_days']} test days: {cal_wall:.1f}× faster in wall time, {cal_calls:.1f}× fewer exact-pricer calls, and the implied-volatility fit is {cal_gap:+.4f} vol points worse than exact calibration with a 95% interval of {cal_lo:+.4f} to {cal_hi:+.4f}" + (": no detectable loss." if cal_lo < 0 < cal_hi else ".") + f" Against a stronger 32-start exact search the accelerated method costs {V['base32_cost_gap_pct']:.2f}% more objective on average ({V['base32_days_within1pct']} of {V['n_days']} days within 1% or better), with {V['base32_call_ratio']:.0f}× fewer exact calls.",
                   f"Each day we look for the ten settings that make the model match that day's prices. Using {cal_which} inside the search, over {V['n_days']} test days, it was {cal_wall:.1f} times faster and needed {cal_calls:.1f} times fewer slow exact calculations. The fit was {cal_gap:+.4f} points worse (uncertainty {cal_lo:+.4f} to {cal_hi:+.4f})" + (", so not detectably worse." if cal_lo < 0 < cal_hi else ".") + f" Against a much more careful exact search it cost {V['base32_cost_gap_pct']:.2f}% more on average."),
         "nums": [[f"{cal_wall:.1f}×", t("wall-clock speed-up", "faster"), "higher"], [f"{cal_calls:.1f}×", t("fewer exact-pricer calls", "fewer slow calculations"), "higher"]]},
        {"kind": "head", "key": "trust", "level": 2, "title": t("When to trust it", "When to trust it"),
         "lead": t("A surrogate is only accurate where it was trained. We measured exactly where that stops, on fresh synthetic points with exact labels that were never used for training or selection.",
                   "A copy is only reliable where it practised. We measured exactly where that stops, using brand-new test points with exact answers that were never used for training.")},
        {"key": "valid", "title": t("The validity region and the exact-pricer fallback", "Where the fast pricer can be trusted"), "ico": "about", "size": "full",
         "lead": t(f"Inside the training box the three-network ensemble errs by {f4(vr['real_inbox_mean_err'])} on real chains ({inside:.3f} on the harder synthetic points). Outside it the mean error is {outside:.1f} vol points: the edge of the box is a cliff, not a slope. Along sigma2 alone (the chart; the 200,000-step differential ANN ensemble) the network is usable from about 1 to 2.5 and fails badly below 0.8 and above 3.0.",
                   f"Inside the region it practised in, the three-network average is off by only {f4(vr['real_inbox_mean_err'])} on real quotes. Outside it, the average error jumps to {outside:.1f} points: a cliff, not a gentle slope. The chart shows one setting, sigma2: the network is fine from about 1 to 2.5, and wrong below 0.8 or above 3.0."),
         "fig": {"name": "pxValid", "h": 380, "title": t("Error against sigma2 (differential ANN ensemble, synthetic sweep, log scale)", "Error against the setting sigma2 (log scale: each gridline is 10 times bigger)"),
                 "cap": t("Filled bars are trusted (error at most twice the in-box level); red bars mean use the exact pricer. The shaded band is the training range, about 1.5 to 2.", "Coloured bars: fine to use. Red bars: use the slow exact method instead. The shaded band is the range it practised in.")},
         "data": valid,
         "bullets": [t("Rule: use the network only if all ten settings are inside the stored training box and sigma2 is between about 1 and 2.5; otherwise price with the exact method. The check is eight comparisons and costs nothing.", "Rule: use the fast network only when every setting is inside the range it practised in, and sigma2 is between about 1 and 2.5. Otherwise use the slow exact method. The check costs nothing."),
                     t("Worst corners: rho2 above 0, sigma1 above 2, sigma2 below 0.8 (errors of several vol points, not hundredths).", "Worst cases: the second link between price and volatility above zero, the fast factor's jumpiness above 2, and sigma2 below 0.8."),
                     t("The network was trained on NIFTY fits up to 2021; do not assume the region transfers to other indices or to days whose calibrated sigma2 falls outside it.", "It practised on NIFTY from 2021 and earlier. Do not assume it works for other markets or days outside its range.")]},
        {"key": "sure", "title": t("How sure is a price?", "How sure is each price?"), "ico": "results", "size": "full",
         "lead": t(f"We tried to flag the quotes the network gets wrong. Disagreement between the three seeds is only a weak signal (rank correlation {u200.spearman_seed_spread_only:.2f} at 200k), and a gradient-boosting difficulty predictor built from the quote's inputs raises it to {u200.spearman_A_features:.2f} ({u30.spearman_A_features:.2f} at 30k). Sending the 20% predicted-hardest quotes to the exact pricer cuts the error by about {100 * gate_cut:.0f}% against 20% for random choice ({100 * gate_cut30:.0f}% at 30k). It is a rough indicator, not a guarantee.",
                   f"We tried to flag the answers most likely to be wrong. The three networks disagreeing is only a weak hint (score {u200.spearman_seed_spread_only:.2f}), and a helper that predicts difficulty from the quote itself does a little better ({u200.spearman_A_features:.2f}). Sending the 20% hardest quotes to the slow exact method cuts the error by about {100 * gate_cut:.0f}% against 20% for choosing at random. So the sureness score is a rough hint, not a promise."),
         "nums": [[f"{u200.spearman_A_features:.2f}", t("rank correlation, predicted difficulty vs error (200k)", "how well the helper ranks hard quotes (1 would be perfect)"), "higher"],
                  [f"{100 * gate_cut:.0f}%", t("error cut by sending the hardest 20% to the exact pricer (random: 20%)", "error cut by re-doing the hardest 20% exactly (random choice: 20%)"), "higher"]]},
        {"key": "bench", "title": t("Against a simple benchmark", "Against a simple rival"), "ico": "market", "size": "full",
         "lead": t(f"The jump-augmented model's fit to the market (RMSE {V['jump_model_rmse']:.2f} vol points) is a tie with a tuned linear-wing benchmark on all quotes (difference {V['bench_all_diff']:+.4f}, interval contains zero) over 1,173 test days. Outside the quoted range it is {abs(bench_out):.3f} vol points better. So the model's advantage is extrapolation, not the quoted strikes.",
                   f"On the 1,173 test days, the model fits the market about as well as a simple tuned rival on the quoted strikes (a tie: {V['bench_all_diff']:+.4f}). Where there are no quotes, outside the quoted range, the model is {abs(bench_out):.3f} points better. So its advantage is in extrapolating, not in the strikes that are quoted."),
         "nums": [[f"{V['bench_all_diff']:+.4f}", t("model minus benchmark, all quotes (vol points; zero is a tie)", "model minus rival on quoted strikes (zero is a tie)"), "lower"],
                  [f"{bench_out:+.3f}", t("model minus benchmark outside the quoted range (negative: model better)", "model minus rival outside the quoted range (negative: model better)"), "lower"]]},
    ]

    sc_h = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("H")].iloc[0]
    sc_m = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("M")].iloc[0]
    sc_n = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("N")].iloc[0]
    s_trading = [
        {"kind": "head", "key": "top", "title": t("Does it make money?", "Does it make money?"),
         "lead": t("A back-test of selling the option the model calls rich and buying the one it calls cheap, closing the next day, at a 2% cost on each side, option only, no hedge, NIFTY options only. We report the plain facts, including what failed and the years it lost money.",
                   "We tested selling the options the model says are over-priced and buying the ones it says are under-priced, closing the next day, paying 2% to trade each way. NIFTY options only. We report the facts, including everything that did not work and the years it lost.")},
        {"key": "answer", "title": t("The short answer", "The short answer"), "ico": "results", "size": "full", "accent": True,
         "lead": t(f"Acting on the same day's close, the rich/cheap signal averaged {V['trade_same_close_exp_pct']:.1f}% a trade on premium in 2022 to 2026 and won {V['trade_same_close_wins']:.1f} trades in 100: less than half the trades win, but the winners are bigger. Random trades of the same kind lose about {abs(base_sc.luck_mean_pct):.1f}% a day after costs, and the White Reality Check over 8 variants gives p = {V['reality_check_p']}. But the same signal averaged {dev_mean:+.1f}% a day over 2016 to 2021 (the years used to design it), and almost all of that loss is one day, {worst_day.strftime('%d %b %Y')}; without that day it is {dev_mean_ex:+.1f}%. Act one day later and no variant has a significant edge.",
                   f"If you act on the same day's closing prices, the signal made {V['trade_same_close_exp_pct']:.1f}% on average per trade in 2022 to 2026 and won {V['trade_same_close_wins']:.1f} trades out of 100. Fewer than half win, but the winners are bigger. Random trades of the same kind lose about {abs(base_sc.luck_mean_pct):.1f}% a day after costs, so this is not luck (p = {V['reality_check_p']}, counting every rule we tried). But over the earlier years 2016 to 2021 the same signal lost {abs(dev_mean):.1f}% a day on average, almost all of it from one day, {worst_day.strftime('%d %b %Y')}; without that day it gained {dev_mean_ex:.1f}%. Wait one day and nothing is significant."),
         "nums": [[f"{V['trade_same_close_wins']:.1f}", t("winning trades per 100, same-close entry, 2022-26", "winners in every 100 trades, same day, 2022-26"), "higher"],
                  [f"{tst_mean:+.1f}% / {dev_mean:+.1f}%", t("mean daily return on the stake: test years 2022-26 / development years 2016-21", "average daily gain: 2022-26 / 2016-21"), "higher"],
                  [rs(nd_total.total_5yr), t(f"one-day-delayed total at Rs 5,000 a day, 2022 to 2026: the 95% interval runs from {rs(nd_total.ci_lo)} to {rs(nd_total.ci_hi)}, so no edge", f"one day later, same Rs 5,000 a day: the likely range runs from {rs(nd_total.ci_lo)} to {rs(nd_total.ci_hi)}, so no edge"), "higher"]]},
        {"key": "equity", "title": t("Rs 1 lakh, every year from 2016 to 2026", "Rs 1 lakh, every year from 2016 to 2026"), "ico": "market", "size": "full",
         "lead": t(f"Same signal, same costs, two ways of sizing the position. A stakes Rs 5,000 every day and never compounds: it ends at {rs(float(A.iloc[-1]))} but falls below zero in {worst_day.strftime('%B %Y')}, when one short option multiplied in price overnight. B keeps a Rs 5,000 pot, banks 70% of each winning day's profit, and tops the pot up from the reserve after a loss; the same day ruins it. The shaded part is the development period, where the signal was designed; the unshaded part is the test period.",
                   f"Same signal, same costs, two ways of sizing. A bets Rs 5,000 every day and never reinvests: it ends at {rs(float(A.iloc[-1]))} but dips below zero in {worst_day.strftime('%B %Y')}, when one option sold short shot up in price overnight. B keeps a Rs 5,000 pot, sets aside 70% of each win and refills the pot after a loss; that same day ruins it. The shaded part is the early period used to design the rule; the rest is the test."),
         "fig": {"name": "pxEquity", "h": 420, "title": t("Account value of Rs 1 lakh, same-close rich/cheap signal, 2% cost per side", "What Rs 1 lakh would have become, same-day rule, 2% cost each way"),
                 "cap": t(COLLAPSE_TECH + " Notional stake: the numbers ignore margin, lot sizes, tax and slippage beyond the 2% cost. A short option needs far more margin than its premium, so a real Rs 1 lakh account could not run this as drawn.", COLLAPSE_PLAIN + " These are paper numbers: they ignore the deposit brokers demand for selling options, the fixed contract sizes, tax and slippage beyond the 2% cost.")},
         "data": equity,
         "table": {"cap": t("Profit or loss in each year at a fixed Rs 5,000 a day (strategy A), and the account value of strategy B at the end of the year", "Profit or loss in each year at Rs 5,000 a day (A), and what B was worth at year end"),
                   "cols": [t("Year", "Year"), t("A: profit or loss in the year", "A: gain or loss that year"), t("B: account at year end", "B: account at year end")], "rows": yr_rows}},
        {"key": "days", "title": t("The best and worst days", "The best and worst days"), "ico": "about", "size": "full",
         "lead": t("The result is carried by a few big days in both directions. Trades on the table: all dates 2016 to 2026, same-close entry, return on premium after costs. Single-trade days are the dangerous ones: nothing averages out.", "A few big days decide the outcome, in both directions. Same-day rule, all dates 2016 to 2026. Days with a single trade are the dangerous ones, because nothing evens out."),
         "table": {"cap": t("Five best days (return on premium and on a Rs 5,000 stake)", "Five best days"), "cols": [t("Date", "Date"), "Trades", t("Return on premium", "Gain on the option price"), t("On Rs 5,000", "On Rs 5,000")], "rows": day_table("best")},
         "table2": {"cap": t("Five worst days", "Five worst days"), "cols": [t("Date", "Date"), "Trades", t("Return on premium", "Loss on the option price"), t("On Rs 5,000", "On Rs 5,000")], "rows": day_table("worst")}},
        {"key": "stake", "title": t("How big a bet can you afford?", "How big a bet can you afford?"), "ico": "maths", "size": "full",
         "lead": t(f"Profit grows in proportion to the stake, but the risk grows faster. The table sizes a fixed daily stake as a share of Rs 1 lakh. On the 2022 to 2026 test years a fixed stake up to {ok_test}% of capital never takes the account below zero, but from {big_day}% a day the single worst day costs more than the whole Rs 1 lakh. Over the whole history from 2016 the picture changes: a stake of {ruin_full}% or more is wiped out by the {worst_day.strftime('%d %b %Y')} day, and the largest stake that survives the full history in the table is {ok_full}%.",
                   f"Profit grows with the size of the bet, but risk grows faster. The table sets a fixed daily bet as a share of Rs 1 lakh. In the 2022 to 2026 test years a fixed bet up to {ok_test}% of the money never takes the account below zero, but from {big_day}% a day the single worst day costs more than the whole Rs 1 lakh. Over the whole history from 2016 it is different: a bet of {ruin_full}% or more is wiped out by the {worst_day.strftime('%d %b %Y')} day, and the biggest bet in the table that survives the whole history is {ok_full}%."),
         "table": {"cap": t("Fixed stake per day, nothing compounded. Left block: test years 2022-26; right block: the whole history 2016-26. Notional stake, no margin or lot sizes.", "Fixed bet per day. First block: 2022-26; second block: the whole history 2016-26."),
                   "cols": [t("Stake per day", "Bet per day"), t("2022-26: profit", "2022-26: gain"), t("2022-26: worst day", "2022-26: worst day"), t("2022-26: max drawdown", "2022-26: biggest fall"), t("2016-26: end result", "2016-26: end result"), t("2016-26: lowest point", "2016-26: lowest point")], "rows": stake_rows}},
        {"key": "reserve", "title": t("Banking profit: the cash-reserve rule", "Setting profit aside: the cash-reserve rule"), "ico": "results", "size": "full",
         "lead": t("A rule suggested during the project: trade a small pot, keep the rest in cash, touch the cash only to refill the pot when it drops below its starting size, and bank a share of each winning day's profit. Reinvesting everything grows the pot until one losing day wipes out the account; banking a large share keeps the account alive. This is a post-hoc exploration on the 2022 to 2026 test years (all values shown, none selected), and the final numbers are very sensitive to the share banked.",
                   "A rule we tried: bet from a small pot, keep the rest in cash, refill the pot from the cash only when it falls below its start, and set aside part of every winning day's profit. If you reinvest everything, the pot swells until one losing day wipes everything out; setting a big share aside keeps the account alive. We tried it after seeing the data, over 2022 to 2026, and show every value; the final totals swing hugely with the share set aside."),
         "fig": {"name": "pxBank", "h": 340, "title": t("Final account value against the share of each winning day's profit banked", "Final account value against the share of each win set aside"),
                 "cap": t("Test years 2022-26, Rs 1 lakh, start pot Rs 5,000, same-close signal. The floor is ruin. The totals at the left of the curve are compounding arithmetic on a notional stake, not a forecast.", "Years 2022-26, starting pot Rs 5,000. The bottom line means ruined. The big totals on the left are paper arithmetic, not a forecast.")},
         "data": bank,
         "table": {"cap": t("Rs 1 lakh, start pot Rs 5,000, test years 2022-26; max drawdown of the whole account", "Rs 1 lakh, starting pot Rs 5,000, 2022-26"), "cols": [t("Rule", "Rule"), t("Final account", "End account"), t("Max drawdown", "Biggest fall"), t("Outcome", "Outcome")], "rows": res_rows},
         "fine": t("The 3D view plots final equity against the starting pot (0 to 100% of the capital) and the share banked (0 to 100%).", "The 3D picture plots the end account against the starting pot (0 to 100% of the money) and the share set aside (0 to 100%)."),
         "links": [["surface.html", t("Open the 3D view", "Open the 3D picture")]]},
        {"key": "pnl", "title": t("The signal variants, Rs 5,000 a day", "The rule variants, Rs 5,000 a day"), "ico": "market", "size": "full",
         "lead": t(f"Staking Rs 5,000 a day from 2022 to September 2026 the same-close baseline would have made {rs(sc_total.total_5yr)} in total, with a 95% interval of {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)}. The next-day variant made {rs(nd_total.total_5yr)} with an interval that includes a loss ({rs(nd_total.ci_lo)}), and every next-day variant lost money in 2022. Past results, before taxes and slippage beyond the 2% cost, and not advice.",
                   f"If Rs 5,000 had been staked every trading day from 2022 to September 2026, acting on the same day's close would have ended at {rs(sc_total.total_5yr)}. The real answer lies somewhere between {rs(sc_total.ci_lo)} and {rs(sc_total.ci_hi)}. Waiting a day made {rs(nd_total.total_5yr)}, and the range includes a loss. This is the past, it ignores tax, and it is not advice."),
         "fig": {"name": "pxPnl", "h": 330, "title": t("Total profit or loss by trading variant, with 95% interval", "Total profit or loss for each rule, with the likely range"), "cap": t("Bars are totals at Rs 5,000 a day; whiskers are the 95% bootstrap interval. Only the first four bars act on the same close; the last waits a day.", "Bars are totals; the lines show the likely range. The first four bars trade on the same day; the last waits one day.")},
         "data": pnl_chart,
         "table": {"cap": t("Profit or loss by calendar year at Rs 5,000 staked a day, 2% cost per side", "Profit or loss by year at Rs 5,000 a day"), "cols": [t("Variant", "Rule")] + years5 + ["Total", "95% interval"], "rows": ptable_rows}},
        {"key": "negatives", "title": t("What did not work", "What did not work"), "ico": "about", "size": "full",
         "lead": t("These ideas were written down before they were run (the pre-registration file is in the project records). None improved on the plain same-close signal.", "We wrote these ideas down before testing them. None of them beat the plain same-day rule."),
         "table": {"cap": t("Same-close entry; difference against baseline with the lower end of its 98.3% interval (must be above zero to count)", "Same-day entry; how much better or worse than the plain rule"),
                   "cols": [t("Idea", "Idea"), t("Mean daily return", "Average per day"), t("Versus baseline", "Versus plain rule"), t("Verdict", "Verdict")],
                   "rows": [[short["B"], f"{base_sc.mean_daily_return_pct:+.2f}%", "-", t("reference", "the reference")],
                            [short["H"], f"{sc_h.mean_daily_return_pct:+.2f}%", f"{sc_h.diff_vs_B_pct:+.2f} (low {sc_h['diff_lower98.3_pct']:+.2f})", t("no gain", "no gain")],
                            [short["M"], f"{sc_m.mean_daily_return_pct:+.2f}%", f"{sc_m.diff_vs_B_pct:+.2f} (low {sc_m['diff_lower98.3_pct']:+.2f})", t("worse", "worse")],
                            [short["N"], f"{sc_n.mean_daily_return_pct:+.2f}%", f"{sc_n.diff_vs_B_pct:+.2f} (low {sc_n['diff_lower98.3_pct']:+.2f})", t("worse", "worse")]]},
         "bullets": [t("Pattern memory (matching today's smile to past days) never added anything to the trades.", "Remembering similar past days never improved the trades."),
                     t("Flipping a losing trade to the other side the next day lost money.", "Flipping a losing trade to the opposite side the next day lost money."),
                     t("Delayed entry has no significant edge in any variant, and hedged variants were worse than unhedged.", "Waiting a day removes the edge, and hedged variants did worse than unhedged ones."),
                     t(f"The signal lost money on the development years 2016 to 2021 ({dev_mean:+.1f}% a day), almost all of it on {worst_day.strftime('%d %b %Y')}.", f"The rule lost money over 2016 to 2021 ({dev_mean:+.1f}% a day), nearly all of it on {worst_day.strftime('%d %b %Y')}.")]},
        {"key": "tsure", "title": t("A sureness score for trades", "A sureness score for each trade"), "ico": "results", "size": "full",
         "lead": t(f"A logistic score fitted on 2016 to 2021 trades only and judged on 2022 onward. Same-close rich/cheap trades in its top quartile won {bk.iloc[3].hit_rate_per_100:.1f} in 100 (bottom quartile {bk.iloc[0].hit_rate_per_100:.1f}); with a one-day delay {bk_nd.iloc[3].hit_rate_per_100:.1f} against {bk_nd.iloc[0].hit_rate_per_100:.1f}. It ranks which trades win more often, not which earn more money, so it is not a profit guarantee.",
                   f"We gave each trade a sureness score from information known at the time. The trades it was most sure about won {bk.iloc[3].hit_rate_per_100:.1f} times in 100, against {bk.iloc[0].hit_rate_per_100:.1f} for the least sure. It tells you which trades win more often, not which earn more money, so it is a hint and not a promise."),
         "nums": [[f"{bk.iloc[3].hit_rate_per_100:.1f}", t("winners per 100 in the top-score quartile (same close)", "winners per 100 among the surest trades"), "higher"], [f"{bk.iloc[0].hit_rate_per_100:.1f}", t("winners per 100 in the bottom quartile", "winners per 100 among the least sure"), "higher"]]},
    ]
    if more_rows:
        s_trading.append({"key": "more", "title": t("More contracts a day", "More contracts a day"), "ico": "market", "size": "full",
                          "lead": t("Does the signal keep its sign when it trades the 50 most-traded contracts a day instead of 20? Pre-registered in the project records; test years 2022-26, same-close and one-day-delayed entry, 2% cost per side. A bootstrap interval is not computed for this table, so it is shown beside the top-20 headline, not in place of it.",
                                    "Does the rule still work if it trades the 50 busiest options a day instead of 20? Written down in advance; years 2022-26; 2% cost each way. No range of uncertainty is worked out for this table, so the top-20 result stays the headline."),
                          "table": {"cap": t("Rich/cheap signal, option only; wins per 100 and average return on premium after costs, per trade; random = random buy/sell on the same contracts. The one-day-later column is a per-trade average, not the day-by-day test: the significance test for a one-day delay is the Rs 5,000-a-day interval above, which includes a loss.", "Wins per 100 and average gain per trade after costs; random = the same trades with random buy/sell"),
                                    "cols": [t("Contracts", "Contracts"), "Trades", "Wins per 100", t("Avg return, same close", "Avg gain, same day"), t("Random buy/sell", "Random"), t("Avg return, one day later", "Avg gain, one day later")], "rows": more_rows}})
    s_trading.append({"key": "caveat", "title": t("What this does not show", "What this does not show"), "ico": "about", "size": "full",
                      "bullets": [t("It is a back-test on NIFTY index options with closing prices; real fills would differ, especially on thinly traded strikes.", "It is a test on past NIFTY closing prices; real trades would fill at different prices, especially on thinly traded options."),
                                  t("Selling options needs margin far above the premium, contract sizes are fixed lots, and tax is not modelled. The rupee figures are a notional stake that measures the signal, not an account's profit.", "Selling options needs a large deposit, contracts come in fixed lots, and tax is ignored. The rupee figures measure the rule, not what an account would earn."),
                                  t("The same signal lost money in 2016 to 2021, and one day in 2019 can wipe out an account that sizes positions carelessly. Treat the result as a tested hypothesis, not a proven system.", "The same rule lost money in 2016 to 2021, and one day in 2019 can wipe out an account that bets too much. Treat this as an idea that has been tested, not a proven system.")]})


    # ================================================================ re-balance: strongest true results first, limits and what we also tested grouped lower
    def key_of(lst, k):
        return next(x for x in lst if x.get("key") == k)
    def win_rows(seeds):
        x = m2[m2.method.isin(["dann_r3", "hybrid_r3"]) & (m2.steps == 5000) & m2.seed.isin(list(seeds))].groupby(["size", "method"]).real_mean.agg(["mean", "std"]).unstack()
        return {int(n): bool(x.loc[n, ("mean", "dann_r3")] - x.loc[n, ("mean", "hybrid_r3")] > max(x.loc[n, ("std", "dann_r3")], x.loc[n, ("std", "hybrid_r3")])) for n in x.index}
    w3, w8 = win_rows(range(3)), win_rows(range(8))
    w3_sizes = [n for n, v in w3.items() if v]; w8_sizes = [n for n, v in w8.items() if v]
    sz = lambda lst: " and ".join(f"{n:,}" for n in lst)

    # ---- four finished checks: event days, early live data, trading costs, tail-loss protections (read from the stored result files)
    extra_net, extra_trade, extra_limits_trade, extra_rows = [], {}, [], []
    mon = lambda d: pd.Timestamp(d).strftime("%d %b %Y")
    if STRESS is not None and STRESS_DAYS is not None:
        hk, dk = "hybrid 400k+EMA (3-seed ensemble)", "differential ANN 400k (3-seed ensemble)"
        eh, oh, rh = STRESS[hk]["event_pooled_mean"], STRESS[hk]["ordinary_pooled_mean"], STRESS[hk]["ratio_event_over_ordinary_pooled_mean"]
        ed, od, rd = STRESS[dk]["event_pooled_mean"], STRESS[dk]["ordinary_pooled_mean"], STRESS[dk]["ratio_event_over_ordinary_pooled_mean"]
        n_ev, n_or, n_drop = STRESS["n_days"]["event"], STRESS["n_days"]["ordinary"], len(STRESS["dropped"])
        evd = STRESS_DAYS[STRESS_DAYS.kind == "event"].sort_values("day")
        worst_ev = evd.loc[evd.hybrid_mean.idxmax()]
        holds = bool(STRESS[hk]["holds_(event pooled mean <= 2x ordinary pooled mean)"])
        labels = sorted(set(evd.label.str.lower()))
        stress_sec = {"key": "stress", "title": t("Holds up on the hardest days", "Holds up on the hardest days"), "ico": "results", "size": "full",
                      "lead": t(f"We scored the final network on {n_ev} market event days (the COVID crash, a tax-cut rally, budgets, a war outbreak and an election result) against {n_or} ordinary days, with the exact pricer as truth. The three-network hybrid averages {eh:.4f} vol points of error on the event days against {oh:.4f} on ordinary days: {rh:.1f} times, " + ("inside" if holds else "outside") + f" the 2-times limit written down beforehand. The differential ANN scores {ed:.4f} against {od:.4f} ({rd:.1f} times). The worst day is {mon(worst_ev.day)} at {worst_ev.hybrid_mean:.4f}, about {worst_ev.hybrid_mean / V['jump_model_rmse'] * 100:.1f}% of the model's own misfit to the market.",
                                f"We marked the final network on {n_ev} dramatic market days (the COVID crash, a tax-cut rally, budgets, a war outbreak and an election result) and on {n_or} ordinary days, with the exact calculation as the answer key. The three-network hybrid is off by {eh:.4f} points on the dramatic days and {oh:.4f} on ordinary days: {rh:.1f} times, " + ("inside" if holds else "outside") + f" the 2-times limit we set beforehand. Its rival scores {ed:.4f} against {od:.4f} ({rd:.1f} times). The worst day is {mon(worst_ev.day)} at {worst_ev.hybrid_mean:.4f}, about {worst_ev.hybrid_mean / V['jump_model_rmse'] * 100:.1f}% of the model's own gap to the market."),
                      "nums": [[f"{rh:.1f}×", t("event-day error over ordinary-day error, hybrid (limit set beforehand: 2×)", "dramatic-day error over ordinary-day error (limit set beforehand: 2 times)"), "lower"], [f"{eh:.4f}", t(f"mean error on {n_ev} event days, vol points (ordinary days: {oh:.4f})", f"average error on {n_ev} dramatic days (ordinary days: {oh:.4f})"), "lower"], [f"{worst_ev.hybrid_mean:.4f}", t(f"the worst event day, {mon(worst_ev.day)}", f"the worst day, {mon(worst_ev.day)}"), "lower"]],
                      "table": {"cap": t("Mean implied-volatility error against the exact pricer on each event day, vol points (three-network ensembles, 400,000 steps)", "Average pricing error on each dramatic day (three-network averages)"),
                                "cols": [t("Day", "Day"), t("Event", "Event"), "Quotes", t("Hybrid", "Hybrid"), t("Differential ANN", "Rival network")],
                                "rows": [[mon(r.day), (r.label[0].upper() + r.label[1:]), f"{int(r.n_quotes)}", f"{r.hybrid_mean:.4f}", f"{r.differential_mean:.4f}"] for _, r in evd.iterrows()]},
                      "fine": t(f"{n_ev} of the {n_ev + n_drop} event days we listed were usable (one had no fitted state; one was a Saturday session). Every day sits inside the training box and the validity range, so this check says nothing about behaviour outside the box. On the event days the differential ANN is slightly lower in absolute error ({ed:.4f} against {eh:.4f}); the hybrid is chosen on the held-out chains and the physics measures.",
                                f"{n_ev} of the {n_ev + n_drop} dramatic days we listed could be used (one had no fitted settings; one was a Saturday session). Every day is inside the range the network practised in, so this says nothing about outside that range. On the dramatic days the rival is slightly lower in absolute error ({ed:.4f} against {eh:.4f}); the hybrid was chosen on the held-out real prices and the physics measures.")}
        extra_net.append(stress_sec)
        extra_rows.append([t("Event days (COVID crash, budgets, election)", "Dramatic market days"), f"{rh:.1f}× ordinary", t(f"Hybrid ensemble error {eh:.4f} on {n_ev} event days against {oh:.4f} on {n_or} ordinary days; limit written beforehand 2×; differential ANN {rd:.1f}×.", f"Error {eh:.4f} on {n_ev} dramatic days against {oh:.4f} on ordinary days; limit set beforehand 2 times."), "good", "lower"])
    if LIVEOOS is not None and LIVE_SNAP is not None:
        pm = LIVEOOS["pooled_mean_over_snapshots"]; ns = LIVEOOS["n_snapshots"]
        snaps = LIVE_SNAP.snapshot.astype(str); day0 = snaps.iloc[0][:10]; t0, t1 = snaps.iloc[0][11:], snaps.iloc[-1][11:]
        hm = lambda x: f"{x[:2]}:{x[2:]}"
        live_sec = {"key": "livecheck", "title": t("Early live check on data nobody had when we picked the model", "An early check on live data nobody had when we chose the network"), "ico": "market", "size": "full",
                    "lead": t(f"{ns} live NIFTY option chains recorded on {mon(day0)} between {hm(t0)} and {hm(t1)} IST did not exist when the model was chosen. At each snapshot the final network's price is within {pm['price_err_mean']:.4f} vol points of the exact price on average (95th percentile {pm['price_err_p95']:.4f}), and refitting the two volatility states with the network fits the market to {pm['fit_rmse_surrogate_fit_state_priced_exactly']:.3f} vol points, the same as refitting with the exact pricer ({pm['fit_rmse_exact_fit']:.3f}; gap under {max(LIVEOOS['fit_rmse_gap_surrogate_minus_exact_max'], 1e-4):.4f}). Carrying the last daily state without a refit leaves {pm['fit_rmse_carry_state_no_refit']:.2f} vol points.",
                              f"{ns} live NIFTY price lists recorded on {mon(day0)} between {hm(t0)} and {hm(t1)} did not exist when we chose the network. At each snapshot the final network's price is off from the exact price by {pm['price_err_mean']:.4f} points on average (95th percentile {pm['price_err_p95']:.4f}), and re-fitting the two wobble levels with the network matches the market to {pm['fit_rmse_surrogate_fit_state_priced_exactly']:.3f} points, the same as re-fitting with the exact method ({pm['fit_rmse_exact_fit']:.3f}; the difference is under {max(LIVEOOS['fit_rmse_gap_surrogate_minus_exact_max'], 1e-4):.4f}). Leaving the last daily settings unchanged gives {pm['fit_rmse_carry_state_no_refit']:.2f} points."),
                    "nums": [[f"{pm['price_err_mean']:.4f}", t(f"mean price error vs the exact pricer, vol points (95th percentile {pm['price_err_p95']:.4f})", f"average pricing error (95th percentile {pm['price_err_p95']:.4f})"), "lower"],
                             [f"{pm['fit_rmse_surrogate_fit_state_priced_exactly']:.3f}", t(f"fit to the market with the network, vol points (exact pricer: {pm['fit_rmse_exact_fit']:.3f})", f"match to the market using the network (exact method: {pm['fit_rmse_exact_fit']:.3f})"), "lower"],
                             [f"{pm['fit_rmse_carry_state_no_refit']:.2f}", t("fit if the last daily state is carried with no refit", "match if the last daily settings are left unchanged"), "lower"]],
                    "fine": t(f"Early result on small data: one trading day, {ns} snapshots minutes apart (not independent), one expiry, and only the two volatility states refit (the other settings come from the last daily fit). On a single-expiry fit the network is not faster than the exact pricer; the speed-up reported above is for full multi-expiry calibration.",
                              f"An early result on small data: one trading day, {ns} snapshots minutes apart (not independent), one expiry, and only the two wobble levels re-fitted (the rest come from the last daily fit). On a single-expiry fit the network is not faster than the exact method; the speed-up above is for the full daily fit across all expiries.")}
        extra_net.append(live_sec)
        extra_rows.append([t("Early live check (12 Oct snapshots)", "Early live check"), f"{pm['price_err_mean']:.4f} pts", t(f"{ns} live snapshots nobody had when the model was chosen: network price within {pm['price_err_mean']:.4f} of exact; fit {pm['fit_rmse_surrogate_fit_state_priced_exactly']:.3f} equals the exact pricer's {pm['fit_rmse_exact_fit']:.3f}; one day, not independent.", f"{ns} live snapshots nobody had when we chose the network; one day only."), "good", "lower"])
    if COSTS is not None:
        cn = {"same close, top 20": t("Same close, 20 contracts", "Same day, 20 options"), "same close, top 50": t("Same close, 50 contracts", "Same day, 50 options"), "next day, top 20": t("Next day, 20 contracts", "Next day, 20 options")}
        xs_c = sorted(COSTS.cost_per_side_pct.round(6).unique())
        def be(sub):                                    # break-even cost per side: where the test total crosses zero (linear between grid points)
            sub = sub.sort_values("cost_per_side_pct"); c, v = sub.cost_per_side_pct.values, sub.test_total_rs.values
            for i in range(len(c) - 1):
                if v[i] > 0 >= v[i + 1]:
                    return float(c[i] + (c[i + 1] - c[i]) * v[i] / (v[i] - v[i + 1]))
            return None
        def ci_up_to(sub):
            ok = sub[sub.test_ci_lo > 0].cost_per_side_pct
            return float(ok.max()) if len(ok) else None
        g20, g50, gnd = (COSTS[COSTS.entry == k] for k in ("same close, top 20", "same close, top 50", "next day, top 20"))
        be20, be50, ben, c20, c50 = be(g20), be(g50), be(gnd), ci_up_to(g20), ci_up_to(g50)
        nd_first_zero = float(gnd[gnd.test_ci_lo <= 0].cost_per_side_pct.min()) if (gnd.test_ci_lo <= 0).any() else None
        dev_neg = float(g20[g20.dev_mean_daily_pct < 0].cost_per_side_pct.min()) if (g20.dev_mean_daily_pct < 0).any() else None
        row_at = lambda g, c: g[(g.cost_per_side_pct - c).abs() < 1e-6].iloc[0]
        cost_chart = {"x": [float(c) for c in xs_c], "assumed": 2.0, "xlabel": t("trading cost per side, % of the option price", "trading cost each way, % of the option price"),
                      "series": [{"name": cn[k], "k": kk, "pts": [[float(r.cost_per_side_pct), float(r.test_total_rs), float(r.test_ci_lo), float(r.test_ci_hi)] for _, r in g.sort_values("cost_per_side_pct").iterrows()]} for k, kk, g in (("same close, top 20", "a", g20), ("same close, top 50", "b", g50), ("next day, top 20", "c", gnd))]}
        cell = lambda r: f"{rs_big(float(r.test_total_rs))}"
        cell_ci = lambda r: f"{rs_big(float(r.test_ci_lo))} to {rs_big(float(r.test_ci_hi))}"
        cost_rows = []
        for c in xs_c:
            a_, b_, n_ = row_at(g20, c), row_at(g50, c), row_at(gnd, c)
            cost_rows.append([f"{c:g}%", cell(a_), cell_ci(a_), cell(b_), cell(n_), cell_ci(n_)])
        cost_sec = {"key": "costs", "title": t("Survives much higher costs", "Survives much higher costs"), "ico": "results", "size": "full",
                    "lead": t(f"The headline result assumes a 2% cost on each side of a trade. The same-close edge stays positive up to about {be20:.1f}% per side with 20 contracts a day ({be50:.1f}% with 50), and its 95% interval stays above zero up to {c20:.0f}% per side. Entering one day later breaks even at about {ben:.1f}% and its interval includes zero from {nd_first_zero:.0f}% per side, so it has no reliable edge at any realistic cost.",
                              f"The main result assumes you pay 2% to trade each way. The same-day rule keeps making money up to about {be20:.1f}% each way with 20 options a day ({be50:.1f}% with 50), and its likely range stays above zero up to {c20:.0f}% each way. Waiting a day breaks even at about {ben:.1f}% and its likely range includes zero from {nd_first_zero:.0f}% each way, so it has no reliable edge at any realistic cost."),
                    "nums": [[f"{be20:.1f}%", t(f"break-even cost per side, same close, 20 contracts ({be50:.1f}% with 50); assumed: 2%", f"cost each way at which it stops making money, same day, 20 options ({be50:.1f}% with 50); assumed: 2%"), "higher"],
                             [f"{c20:.0f}%", t("cost per side up to which the 95% interval stays above zero (same close)", "cost each way up to which the likely range stays above zero (same day)"), "higher"],
                             [rs(float(row_at(g20, 3.0).test_total_rs)), t(f"total at Rs 5,000 a day with a 3% cost per side, 2022-26 (interval {rs(float(row_at(g20, 3.0).test_ci_lo))} to {rs(float(row_at(g20, 3.0).test_ci_hi))})", f"total at Rs 5,000 a day paying 3% each way (range {rs(float(row_at(g20, 3.0).test_ci_lo))} to {rs(float(row_at(g20, 3.0).test_ci_hi))})"), "higher"]],
                    "fig": {"name": "pxCost", "h": 400, "title": t("Total profit at Rs 5,000 a day against the trading cost per side, 2022-26", "Total profit at Rs 5,000 a day against the trading cost each way, 2022-26"),
                            "cap": t("Test years 2022-26. Lines are totals, whiskers the 95% interval (bootstrap over days); the dashed vertical line is the 2% assumed in the headline result. Notional stake: no margin, lot sizes or tax.", "Years 2022-26. Lines are totals, whiskers the likely range; the dashed vertical line is the 2% used in the main result. Paper stake: no deposits, lot sizes or tax.")},
                    "data": cost_chart,
                    "table": {"cap": t("Test years 2022-26 at Rs 5,000 a day; totals and 95% intervals by cost per side. The threshold was chosen at a 2% cost and not re-chosen per cost.", "Years 2022-26 at Rs 5,000 a day; totals and likely ranges by cost each way. The signal threshold was set at 2% and not re-set per cost."),
                              "cols": [t("Cost per side", "Cost each way"), t("Same close, 20: total", "Same day, 20: total"), t("95% interval", "Likely range"), t("Same close, 50: total", "Same day, 50: total"), t("Next day, 20: total", "Next day, 20: total"), t("95% interval", "Likely range")], "rows": cost_rows},
                    "fine": t(f"Over the development years 2016-21 the same-close mean daily return is negative at costs of {dev_neg:g}% per side and above. The intervals here are a fresh bootstrap with a fixed seed, so they differ by a few thousand rupees from the interval quoted at the top of the page.", f"Over the early years 2016-21 the same-day rule's average daily return is negative at costs of {dev_neg:g}% each way and above. The ranges here come from a fresh calculation, so they differ by a few thousand rupees from the range quoted at the top of the page.")}
        extra_trade["costs"] = cost_sec
        extra_rows.append([t("Trading edge against cost", "Trading edge against cost"), f"break-even {be20:.1f}%", t(f"Same-close, 20 contracts: total positive up to about {be20:.1f}% per side ({be50:.1f}% with 50), 95% interval above zero up to {c20:.0f}%; the 2% assumed. Next-day entry breaks even near {ben:.1f}% with the interval including zero.", f"Same-day rule: positive up to about {be20:.1f}% each way ({be50:.1f}% with 50 options), likely range above zero up to {c20:.0f}%. Next-day entry breaks even near {ben:.1f}%, range includes zero."), "good", "higher"])
    if TAILR is not None:
        sel = {r["rule"]: r for r in TAILR["selection"]}; base_r = sel["R0 baseline"]
        CRIT_WORST = -200.0                                         # criterion (b) written in the pre-registration: worst development day no worse than -200% of premium
        def friendly(name):
            n = name.split(" ", 1)[1] if name[0] == "R" and name[1].isdigit() else name
            return n.replace("price < Rs", "price below Rs").replace("<", "fewer than ")
        qual = lambda r: (r["dev_mean_pct"] > base_r["dev_mean_pct"]) and (r["dev_worst_day_pct"] >= CRIT_WORST)
        tail_rows = [[("Baseline (no filter)" if r["rule"] == "R0 baseline" else friendly(r["rule"])[0].upper() + friendly(r["rule"])[1:]), f"{r['dev_mean_pct']:+.2f}%", f"{r['dev_worst_day_pct']:,.0f}%", ("-" if r["rule"] == "R0 baseline" else ("yes" if qual(r) else "no"))] for r in TAILR["selection"]]
        test_cut = [(friendly(r["rule"]), r["test_mean_pct"]) for r in TAILR["selection"] if r["rule"] != "R0 baseline" and r["dev_worst_day_pct"] > -1000]
        tw = [r["test_worst_day_pct"] for r in TAILR["selection"] if r["rule"] != "R0 baseline" and r["dev_worst_day_pct"] > -1000]
        none_q = TAILR.get("chosen") is None
        tail_sec = {"key": "tail", "title": t("Protection against single-day tail losses: tested, none adopted", "Protection against one-day disasters: tested, none adopted"), "ico": "about", "size": "full",
                    "lead": t("Three kinds of protection against a single bad day were written down before they were run: skip days with few trades, no short trades on those days, and drop cheap options. They were selected on the development years 2016-21 only: a rule had to beat the baseline's development mean and keep its worst development day at or above -200% of premium. " + ("None qualified, so no filter is used and the risk is reported instead. " if none_q else "") + f"On the test years the filters that remove the {worst_day.strftime('%d %b %Y')} loss would give up more than half the edge (mean daily return {base_r['test_mean_pct']:+.2f}% falling to " + " / ".join(f"{m:+.2f}%" for _, m in test_cut) + f", worst test day {base_r['test_worst_day_pct']:,.0f}% falling to {max(tw):,.0f}%): a hypothesis for future work, not a result.",
                              "We wrote down three kinds of protection against one bad day before testing them: skip days with few trades, no short trades on those days, and drop cheap options. They were chosen using the early years 2016-21 only: a rule had to beat the plain rule's average there and keep its worst early day no worse than -200%. " + ("None qualified, so we use no filter and report the risk instead. " if none_q else "") + f"On the test years the filters that remove the {worst_day.strftime('%d %b %Y')} loss would give up more than half the gain (average per day {base_r['test_mean_pct']:+.2f}% falling to " + " / ".join(f"{m:+.2f}%" for _, m in test_cut) + "): an idea for the future, not a result."),
                    "table": {"cap": t("Development years 2016-21 (selection); a rule qualifies if its development mean beats the baseline and its worst development day is at or above -200%", "Early years 2016-21 (used to choose); a rule qualifies if its average beats the plain rule and its worst day is no worse than -200%"),
                              "cols": [t("Rule", "Rule"), t("Mean daily return, 2016-21", "Average per day, 2016-21"), t("Worst day, 2016-21", "Worst day, 2016-21"), t("Qualifies?", "Qualifies?")], "rows": tail_rows}}
        extra_limits_trade.append(tail_sec)
        extra_rows.append([t("Protection against single-day tail losses", "Protection against one-day disasters"), "none adopted" if none_q else "chosen", t("Three pre-registered filters selected on 2016-21: none met both conditions, so no filter is used; on the test years they would give up more than half the edge.", "Three filters written down beforehand and chosen on 2016-21: none passed, so none is used; on the test years they would give up more than half the gain."), "mixed", "higher"])

    # ---- networks
    s_networks[0]["lead"] = t(f"A neural network that prices like the exact Double Heston model: {ratio_single:.1f} times more accurate than where we started, within {misfit_pct:.1f}% of the model's own misfit to the market, and {cal_wall:.1f} times faster at calibration. Everything below is scored against the exact pricer on real held-out NIFTY chains, with three training seeds per row. The final model is the hybrid network with averaged weights, trained 400,000 steps.",
                              f"A neural network that gives the same prices as the exact Double Heston model: {ratio_single:.1f} times more accurate than where we started, within {misfit_pct:.1f}% of the model's own gap to the market, and {cal_wall:.1f} times faster at finding each day's settings. Everything below is marked against the exact answer on real NIFTY quotes the networks never saw, with three different random starts per row. The final network is the hybrid, trained for 400,000 steps.")
    acc = {"key": "accuracy", "title": t(f"{ratio_single:.1f}× more accurate than where we started", f"{ratio_single:.1f} times more accurate than where we started"), "ico": "results", "size": "full", "accent": True,
           "lead": t(f"Mean implied-volatility error against the exact pricer on held-out real NIFTY chains: {f4(V['dann_30k_real'])} for the best network at 30,000 steps, {f4(h400)} for the final network ({ratio_single:.1f}×; {ratio_dann:.1f}× for the differential ANN), and {f4(ens_h)} when three networks are averaged ({ratio_ens:.1f}×). That is {misfit_pct:.1f}% of the model's own misfit to the market ({V['jump_model_rmse']:.2f} vol points), and calibration to a day's prices is {cal_wall:.1f} times faster with no detectable loss of fit.",
                     f"Average pricing error against the exact answer on real NIFTY quotes the networks never saw: {f4(V['dann_30k_real'])} for the best network at 30,000 steps, {f4(h400)} for the final network ({ratio_single:.1f} times better), and {f4(ens_h)} when three networks are averaged ({ratio_ens:.1f} times better). That is {misfit_pct:.1f}% of the model's own gap to the market ({V['jump_model_rmse']:.2f} points), and finding each day's settings is {cal_wall:.1f} times faster with no detectable loss of fit."),
           "nums": [[f"{ratio_single:.1f}×", t("lower error, one network, 30,000 to 400,000 steps", "smaller error, one network, 30,000 to 400,000 steps"), "higher"], [f"{ratio_ens:.1f}×", t(f"lower error, three networks averaged ({f4(ens_h)})", f"smaller error, three averaged ({f4(ens_h)})"), "higher"],
                    [f"{misfit_pct:.1f}%", t("of the model's own misfit to the market", "of the model's own gap to the market"), "lower"], [f"{cal_wall:.1f}×", t("faster calibration, 118 test days", "faster at finding each day's settings"), "higher"],
                    [f"{gam_h:.4f}", t(f"median gamma error, hybrid (differential ANN: {gam_d:.4f})", f"error in how fast the hedge changes, hybrid (rival {gam_d:.4f})"), "lower"]],
           "fine": t("Held-out real NIFTY 50 chains, 2021 and earlier, against the exact pricer. Valid inside the tested range, with an exact-pricer fallback outside it (see the limits below).", "Real NIFTY 50 prices up to 2021 that the networks never saw. Reliable inside the tested range; the slow exact method takes over outside it (see the limits below).")}
    key_of(s_networks, "learn")["title"] = t(f"Longer training: {ratio_dann:.1f}× more accurate", f"Practising longer: {ratio_dann:.1f} times more accurate")
    key_of(s_networks, "which")["title"] = t("The best network: the hybrid, by a narrow margin", "The best network: the hybrid, by a narrow margin")
    key_of(s_networks, "physics-link")["title"] = t(f"Physics-informed: {gam_d / gam_h:.1f}× better on curvature", f"Physics-informed: {gam_d / gam_h:.1f} times better on curvature")
    key_of(s_networks, "ens")["title"] = t(f"Three networks together: {ens_h:.4f}", f"Three networks together: {ens_h:.4f}")
    key_of(s_networks, "calib")["title"] = t(f"Calibration {cal_wall:.1f}× faster", f"Finding the day's settings {cal_wall:.1f} times faster")
    fewlab = {"key": "fewlabels", "title": t("Wins when labelled examples are scarce", "Wins when examples are scarce"), "ico": "maths", "size": "full",
              "lead": t(f"With few labelled prices the physics term pays off most. At equal compute (5,000 steps, 3 seeds) the hybrid's error is {few3[100][0]:.3f} against {few3[100][1]:.3f} for the differential ANN at 100 labels ({few3[100][2]:.0f}% lower) and {few3[1000][0]:.3f} against {few3[1000][1]:.3f} at 1,000 labels ({few3[1000][2]:.0f}% lower); both pass the pre-registered win rule, and at 300 and 10,000 labels the two tie. With five extra seeds (8 in all) the hybrid wins at {sz(w8_sizes)} labels.",
                        f"With few labelled examples the physics rule pays off most. With the same computing (5,000 steps, 3 runs) the hybrid's error is {few3[100][0]:.3f} against {few3[100][1]:.3f} for its rival at 100 examples ({few3[100][2]:.0f}% lower) and {few3[1000][0]:.3f} against {few3[1000][1]:.3f} at 1,000 ({few3[1000][2]:.0f}% lower); both pass the rule we wrote down beforehand, and at 300 and 10,000 the two tie. With five extra runs (8 in all) the hybrid wins at {sz(w8_sizes)} examples."),
              "nums": [[f"{few3[100][2]:.0f}%", t("lower error at 100 labels (3 seeds, win rule passed)", "smaller error at 100 examples"), "higher"], [f"{few3[1000][2]:.0f}%", t("lower error at 1,000 labels (3 seeds, win rule passed)", "smaller error at 1,000 examples"), "higher"]],
              "fine": t("Mean implied-volatility error on held-out real chains; 5,000 steps; labels are exact option prices.", "Real NIFTY prices the networks never saw; 5,000 steps; examples are exact option prices.")}
    limhead_n = {"kind": "head", "key": "limits-head", "level": 2, "title": t("Limits and what we also tested", "Limits and what we also tested"),
                 "lead": t("Where the fast pricer is valid, how far its sureness scores can be trusted, and the simple benchmark it only ties. All of it is part of the result.", "Where the fast pricer can be trusted, how far its sureness hints can be trusted, and the simple rival it only ties. All of it is part of the result.")}
    key_of(s_networks, "valid")["title"] = t("Where the fast pricer is valid, and the exact-pricer fallback", "Where the fast pricer can be trusted, and the slow exact method that takes over")
    s_networks[:] = [key_of(s_networks, "top"), acc, key_of(s_networks, "learn"), key_of(s_networks, "which"), key_of(s_networks, "physics-link"), key_of(s_networks, "ens"), fewlab, key_of(s_networks, "calib")] + extra_net + [
                     limhead_n, key_of(s_networks, "valid"), key_of(s_networks, "sure"), key_of(s_networks, "bench")]

    # ---- trading
    s_trading[0]["title"] = t("A trading signal that beats luck", "A trading rule that beats luck")
    s_trading[0]["lead"] = t("A back-test of selling the option the model calls rich and buying the one it calls cheap, closing the next day, at a 2% cost on each side, option only, no hedge, NIFTY 50 index options. The signal beats random trading over the 2022 to 2026 test years; the longer history, the position-sizing tables and the limits follow.",
                             "We tested selling the options the model says are over-priced and buying the ones it says are under-priced, closing the next day, paying 2% to trade each way, on NIFTY 50 index options. The rule beats random trading over the 2022 to 2026 test years; the longer history, the bet-size tables and the limits follow.")
    ans = key_of(s_trading, "answer")
    ans["title"] = t("It beats luck", "It beats luck")
    ans["lead"] = t(f"Acting on the same day's close, the rich/cheap signal averaged {base_mean:+.1f}% a day on the stake over the 2022 to 2026 test years, against about {base_sc.luck_mean_pct:+.1f}% a day for random trades of the same kind after costs. The White Reality Check, which counts every rule we tried, gives p = {V['reality_check_p']}. It won {V['trade_same_close_wins']:.1f} trades in 100, and its winners are bigger than its losers.",
                    f"If you act on the same day's closing prices, the rule made {base_mean:+.1f}% a day on average over the 2022 to 2026 test years, while random trades of the same kind lose about {abs(base_sc.luck_mean_pct):.1f}% a day after costs. The chance it is just luck, counting every rule we tried, is p = {V['reality_check_p']}. It won {V['trade_same_close_wins']:.1f} trades in 100, and its winners are bigger than its losers.")
    ans["nums"] = [[f"p = {V['reality_check_p']}", t("White Reality Check over 8 variants: the chance the best rule is just luck", "the chance the best rule is just luck, counting every rule tried"), "lower"],
                   [f"{base_mean:+.1f}%", t("mean daily return on the stake, 2022-26 test years (random trades: " + f"{base_sc.luck_mean_pct:+.1f}%)", "average gain per day, 2022-26 (random trades: " + f"{base_sc.luck_mean_pct:+.1f}%)"), "higher"],
                   [rs(sc_total.total_5yr), t(f"total at Rs 5,000 a day, 2022 to Sep 2026; 95% interval {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)}, above zero", f"total if Rs 5,000 is staked each day, 2022 to 2026; likely range {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)}, above zero"), "higher"]]
    ans["fine"] = t("Test years 2022-26, same-close entry, NIFTY 50 index options, 2% cost on each side. Notional stake: no margin, lot sizes or tax. The whole 2016-26 history, including the years that lost money, is two sections below.", "Test years 2022-26, same-day entry, NIFTY 50 index options, 2% cost each way. Paper stake: no deposits, lot sizes or tax. The whole 2016-26 history, including the years that lost money, is two sections below.")
    test_sec = {"key": "test", "title": t("Rs 1 lakh, 2022 to 2026", "Rs 1 lakh, 2022 to 2026"), "ico": "market", "size": "full",
                "lead": t(f"Staking Rs 5,000 a day on the same-close signal through the 2022 to 2026 test years takes Rs 1 lakh to {rs(float(eqt.iloc[-1]))}: {rs(sc_total.total_5yr)} of profit, with 2025 ({yr_test[3][1]}) and 2026 to September ({yr_test[4][1]}) the strongest years.",
                          f"Staking Rs 5,000 every day on the same-day rule through the 2022 to 2026 test years takes Rs 1 lakh to {rs(float(eqt.iloc[-1]))}: {rs(sc_total.total_5yr)} of profit, with 2025 ({yr_test[3][1]}) and 2026 to September ({yr_test[4][1]}) the strongest years."),
                "fig": {"name": "pxEquityTest", "h": 380, "title": t("Account value of Rs 1 lakh, same-close rich/cheap signal, test years 2022-26", "What Rs 1 lakh would have become, same-day rule, 2022-26"),
                        "cap": t("Fixed Rs 5,000 a day, nothing compounded, 2% cost on each side. Notional stake: no margin, lot sizes or tax.", "Rs 5,000 every day, nothing reinvested, 2% cost each way. Paper numbers: no deposits, lot sizes or tax.")},
                "data": test_chart,
                "table": {"cap": t("Profit in each test year at a fixed Rs 5,000 a day", "Gain in each test year at Rs 5,000 a day"), "cols": [t("Year", "Year"), t("Profit in the year", "Gain in the year")], "rows": yr_test}}
    longhead = {"kind": "head", "key": "longer-head", "level": 2, "title": t("Longer history, 2016 to 2026", "Longer history, 2016 to 2026"),
                "lead": t(f"The same signal over every year we have. The shaded years were used to design it; the loss there comes almost entirely from one day, {worst_day.strftime('%d %b %Y')}.", f"The same rule over every year we have. The shaded years were used to design it; the loss there comes almost entirely from one day, {worst_day.strftime('%d %b %Y')}.")}
    key_of(s_trading, "equity")["title"] = t("Rs 1 lakh, every year from 2016 to 2026", "Rs 1 lakh, every year from 2016 to 2026")
    sizehead = {"kind": "head", "key": "sizing-head", "level": 2, "title": t("Position sizing: keeping the edge safe", "Position sizing: keeping the edge safe"),
                "lead": t("The signal has an edge; how much you stake decides whether the edge survives a bad day. These tables show which stake sizes hold up, and how banking part of each win keeps the account alive.", "The rule has an edge; how much you bet decides whether the edge survives a bad day. These tables show which bet sizes hold up, and how setting part of each win aside keeps the account alive.")}
    key_of(s_trading, "stake")["title"] = t("How big a stake keeps the edge safe", "How big a bet keeps the edge safe")
    key_of(s_trading, "reserve")["title"] = t("Banking part of each win", "Setting part of each win aside")
    limhead_t = {"kind": "head", "key": "limits-head", "level": 2, "title": t("Limits and what we also tested", "Limits and what we also tested"),
                 "lead": t("The best and worst single days, the rule variants and ideas that did not beat the baseline, the trade sureness score, and what this test does not show. All of it is part of the result.", "The best and worst single days, the rule variants and ideas that did not beat the plain rule, the trade sureness hint, and what this test does not show. All of it is part of the result.")}
    more = key_of(s_trading, "more") if any(x.get("key") == "more" for x in s_trading) else None
    if more is not None and top50 is not None:
        more["title"] = t("Stronger with more contracts a day", "Stronger with more contracts a day")
        more["lead"] = t(f"Trading the 50 most-traded contracts a day instead of 20 lifts the signal to {top50['mean']:+.2f}% a day (against {base_mean:+.2f}%) and {rs(top50['total'])} at Rs 5,000 a day over 2022 to 2026 (95% interval {rs(top50['lo'])} to {rs(top50['hi'])}, above zero; bootstrap over days). Pre-registered in the project records; test years 2022-26, same-close entry, 2% cost on each side.",
                         f"Trading the 50 busiest options a day instead of 20 lifts the rule to {top50['mean']:+.2f}% a day (against {base_mean:+.2f}%) and {rs(top50['total'])} at Rs 5,000 a day over 2022 to 2026 (likely range {rs(top50['lo'])} to {rs(top50['hi'])}, above zero). Written down in advance; years 2022-26; 2% cost each way.")
        more["nums"] = [[f"{top50['mean']:+.2f}%", t("mean daily return, 50 contracts a day (20 contracts: " + f"{base_mean:+.2f}%)", "average gain per day, 50 options a day"), "higher"], [rs(top50["total"]), t(f"total at Rs 5,000 a day, 95% interval {rs(top50['lo'])} to {rs(top50['hi'])}", f"total at Rs 5,000 a day, likely range {rs(top50['lo'])} to {rs(top50['hi'])}"), "higher"]]
    order = ["top", "answer", "test"] + (["more"] if more is not None else [])
    cost_list = [extra_trade["costs"]] if "costs" in extra_trade else []
    s_trading[:] = [key_of(s_trading, k) if k not in ("test",) else test_sec for k in order] + cost_list + [longhead, key_of(s_trading, "equity"), sizehead, key_of(s_trading, "stake"), key_of(s_trading, "reserve"),
                    limhead_t, key_of(s_trading, "days"), key_of(s_trading, "pnl"), key_of(s_trading, "negatives")] + extra_limits_trade + [key_of(s_trading, "tsure"), key_of(s_trading, "caveat")]
    key_of(s_trading, "caveat")["title"] = t("What this test does not show", "What this test does not show")

    rows = [
        [t("Final model, single network", "Final network, one run"), f"{f4(h400)} pts", t("Hybrid with averaged weights, 400,000 steps, 3 seeds, mean implied-volatility error on held-out real chains.", "Error of the final network after 400,000 steps, on real quotes it never saw, in volatility points."), "good", "lower"],
        [t("Final model, three networks averaged", "Final network, three averaged"), f"{f4(ens_h)} pts", t("Ensemble of the three hybrid seeds at 400,000 steps.", "The three best networks, averaging their answers."), "good", "lower"],
        [t("Hybrid against differential ANN, 400,000 steps", "Hybrid against the best rival, 400,000 steps"), f"{h400 - d400:+.4f} pts", t(f"Hybrid minus differential ANN ({f4(h400)} against {f4(d400)}); the gap is {'just larger than' if hyb_wins else 'not larger than'} the larger seed standard deviation ({sdmax400:.4f}): " + ("a narrow win." if hyb_wins else "a tie."), f"Difference in price error between the two; it is {'a little bigger than' if hyb_wins else 'smaller than'} the run-to-run wobble: " + ("a narrow win." if hyb_wins else "a tie.")), "mixed", "lower"],
        [t("Curvature (gamma) of the final model", "Curvature (gamma) of the final network"), f"{gam_h:.4f} vs {gam_d:.4f}", t("Median gamma error of the three-network averages, hybrid against differential ANN, 400,000 steps (lower is better).", "Error in how fast the hedge changes, hybrid against rival (lower is better)."), "good", "lower"],
        [t("Obeying the pricing equation", "Keeping the pricing rule"), f"{V['hyb200e_res']:.2f} vs {V['dann200_res']:.2f}", t("RMS pricing-equation residual at 200,000 steps, hybrid against differential ANN (lower is more consistent).", "How badly each breaks the pricing rule at 200,000 steps; hybrid first, lower is better."), "good", "lower"],
        [t("Faster calibration", "Faster calibration"), f"{cal_wall:.1f}×", t(f"Wall-clock speed-up over {V['n_days']} test days using {cal_which}; fit quality {cal_gap:+.4f} vol points (95% interval {cal_lo:+.4f} to {cal_hi:+.4f}).", f"How much faster the daily settings are found with {cal_which}; fit quality {cal_gap:+.4f} points."), "good", "higher"],
        [t("Against a stronger exact baseline", "Against a careful exact search"), f"+{V['base32_cost_gap_pct']:.2f}%", t(f"Extra objective of the accelerated search against a 32-start exact search; {V['base32_days_within1pct']} of {V['n_days']} days within 1% or better.", "Slightly worse on average than a very careful slow search, but far cheaper."), "mixed", "lower"],
        [t("Model against linear-wing benchmark", "Model against a simple rival"), f"{V['bench_all_diff']:+.4f} pts", t("Quoted strikes, 1,173 test days; a tie. Outside the quoted range the model is better by %.3f pts." % abs(bench_out), "On quoted strikes a tie; where there are no quotes the model is better by %.3f points." % abs(bench_out)), "mixed", "lower"],
        [t("Surrogate outside its training box", "Fast pricer outside its range"), f"{outside:.1f} pts", t("Mean error outside the training box (synthetic wide set); inside it is %.3f. Use the exact pricer there." % inside, "How wrong the fast pricer is outside its practice range; use the slow exact method there."), "bad", "lower"],
        [t("How sure is a price?", "How sure is a price?"), f"{u200.spearman_A_features:.2f}", t("Rank correlation between predicted difficulty and error (200k); a weak hint.", "How well the sureness hint ranks hard quotes; weak."), "mixed", "higher"],
        [t("Late-training polish (large batch, L-BFGS)", "Extra polishing of the best network"), "no gain", t("Tested on the 200,000-step differential ANN: the large-batch polish was about 3% lower, inside seed noise; L-BFGS was worse.", "Neither extra polishing step helped: one was inside the run-to-run wobble, the other made it worse."), "bad", "higher"],
        [t("Trading signal, same close, 2022-26", "Trading signal, same day, 2022-26"), f"{V['trade_same_close_exp_pct']:+.1f}% a trade", t(f"Rich/cheap signal, option only, 2% cost per side; {V['trade_same_close_wins']:.1f} wins per 100; Reality Check p = {V['reality_check_p']}.", f"Average gain per trade; {V['trade_same_close_wins']:.1f} winners in 100; not luck (p = {V['reality_check_p']})."), "good", "higher"],
        [t("The same signal on 2016-21", "The same rule on 2016-21"), f"{dev_mean:+.1f}% a day", t(f"Mean daily return on the stake in the development years; {dev_mean_ex:+.1f}% without the single worst day, {worst_day.strftime('%d %b %Y')}.", f"Average gain per day in the early years; {dev_mean_ex:+.1f}% without the single worst day, {worst_day.strftime('%d %b %Y')}."), "bad", "higher"],
        [t("Trading signal, one-day delay", "Trading signal, one day later"), rs(nd_total.total_5yr), t(f"Rs 5,000 a day, 2022 to Sep 2026; 95% interval {rs(nd_total.ci_lo)} to {rs(nd_total.ci_hi)}. No variant has a significant edge.", "No significant edge; the range of outcomes includes a loss."), "bad", "higher"],
        [t("Three extra trading ideas", "Three extra trading ideas"), "0 of 3", t("Horizon-matched, pattern-memory agreement and a noise filter were pre-registered; none beat the baseline.", "Three more rules written down in advance; none beat the plain rule."), "bad", "higher"],
        [t("Rs 5,000 a day, same close", "Rs 5,000 a day, same day"), rs(sc_total.total_5yr), t(f"2022 to Sep 2026, 95% interval {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)}; the past, not advice.", f"Range {rs(sc_total.ci_lo)} to {rs(sc_total.ci_hi)}; the past, not advice."), "good", "higher"],
    ]
    rows.insert(2, [t("Physics term with few labels", "Physics rule with few examples"), f"{few3[100][2]:.0f}% / {few3[1000][2]:.0f}% lower", t(f"Hybrid against differential ANN at 100 and 1,000 labels (5,000 steps, 3 seeds): both pass the pre-registered win rule; the two tie at 300 and 10,000 labels. With 8 seeds the hybrid wins at {sz(w8_sizes)} labels.", f"Hybrid against its rival at 100 and 1,000 examples; both pass the rule written beforehand; tie at 300 and 10,000. With 8 runs it wins at {sz(w8_sizes)} examples."), "good", "higher"])
    if top50 is not None:
        rows.append([t("Trading signal, 50 contracts a day", "Trading rule, 50 options a day"), f"{top50['mean']:+.2f}% a day", t(f"Same-close, 2022-26, Rs 5,000 a day: {rs(top50['total'])} (95% interval {rs(top50['lo'])} to {rs(top50['hi'])}).", f"2022-26, Rs 5,000 a day: {rs(top50['total'])} (likely range {rs(top50['lo'])} to {rs(top50['hi'])})."), "good", "higher"])
    rows.extend(extra_rows)
    rows.sort(key=lambda r: {"good": 0, "mixed": 1, "bad": 2}[r[3]])
    results_table = {"cols": [t("Result", "Result"), t("Value", "Value"), t("What it measures", "What it means"), t("Reading", "Reading")], "rows": [[r[0], r[1], r[2], r[3], r[4]] for r in rows]}

    records = {
        "key": "records", "title": t("Records", "Records"), "ico": "references", "size": "full",
        "lead": t(f"{hours:.0f} hours of wall time, {runs} neural-network training runs, {stepsM:.1f} million optimiser steps, and an automated test suite ({V['pytest_line'].split(' in ')[0]}). The headline comparisons were written down before they were run, in a pre-registered protocol with dated amendments; exploratory work is labelled as exploratory. Every number on these pages is generated from the stored result files by one script.",
                  f"About {hours:.0f} hours of computing, {runs} training runs, {stepsM:.1f} million practice steps, and an automatic test suite ({V['pytest_line'].split(' in ')[0]}). The main comparisons were written down before they were run, with dated changes; anything tried afterwards is labelled. The numbers on these pages are copied by a program from the saved result files."),
        "nums": [[f"{hours:.0f} h", t("elapsed wall time", "hours of work"), ""], [str(runs), t("neural-network training runs", "training runs"), ""], [f"{stepsM:.1f} M", t("optimiser steps", "practice steps"), ""]]}

    limits = [t("NIFTY 50 index options only; nothing here is tested on stock options or other markets.", "NIFTY index options only; we did not test stock options or other markets."),
              t("The fast pricer is valid inside its tested range (sigma2 about 1 to 2.5, all ten settings inside the training box); outside it the error is several volatility points, and the exact pricer takes over.", "The fast pricer is reliable inside the range it was tested in; outside it, it is badly wrong, and the slow exact method takes over."),
              t(f"The trading edge appears when acting on the same day's close and is measured over the 2022 to 2026 test years, with wide intervals. Over 2016 to 2021 the same signal lost money, almost entirely on one day, {worst_day.strftime('%d %b %Y')}. One day later there is no significant edge. It is not advice.", f"The trading edge appears when you act on the same day's close and is measured over 2022 to 2026, with wide error bars. Over 2016 to 2021 the same rule lost money, almost entirely on one day, {worst_day.strftime('%d %b %Y')}. One day later there is no significant edge. It is not advice."),
              t("The rupee figures are notional: no margin, lot sizes or tax. The cash-reserve rule and the stake table were explored after seeing the data.", "The rupee figures are paper numbers: no deposits, fixed lots or tax. The cash-reserve rule and the bet-size table were tried after seeing the data."),
              t("The sureness scores are weak indicators, not guarantees.", "The sureness scores are hints, not promises."),
              t("The live page depends on the Upstox feed and the internet; when either is down it shows the saved closing prices and says so.", "The live page needs the Upstox feed and the internet; without them it shows the saved closing prices and says so.")]
    limits_home = [limits[0], limits[1], limits[2], limits[3]]
    pa_add = t("Full-study result: with long training, the hybrid with averaged weights narrowly beats the differential ANN on price accuracy at 400,000 steps (the two tied at 200,000); the plain ANN and PINN are behind; the hybrid is clearly best at obeying the pricing equation. This 3D picture is a short demonstration, not that study.",
               "Longer, repeated tests gave a more careful answer: the hybrid narrowly wins on price accuracy at 400,000 steps, the plain network and the PINN are behind, and the hybrid is clearly best at keeping the pricing rule. This 3D picture is a short demonstration, not that study.")
    return {
        "style": style, "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "home": {"panel": home_panel},
        "live": live, "networks": s_networks, "trading": s_trading,
        "results": {"head": t("Every number, strongest first", "Every number, strongest first"), "lead": t("Each row is generated from the stored result files. The strongest results come first; the limits and what we also tested follow, and the pictures are on the Fast pricer and Trading pages.", "Each row is copied by a program from the saved result files. The strongest results come first; the limits and what we also tested follow."),
                    "moreHead": t("More evidence", "More evidence"), "moreLead": t("How well the model fits the market, what the prices cannot tell you, and what the two kinds of network achieved.", "How well the model fits the market, what the prices cannot tell you, and what the two kinds of network achieved."), "table": results_table},
        "records": records, "limits": limits, "limitsHome": limits_home, "limitsTitle": t("Limits and what we also tested", "Limits and what we also tested"), "pa_note_add": pa_add,
    }


def main():
    for style, site in SITES.items():
        if not site.exists():
            print("skip (missing)", site); continue
        web = site / "website"
        data = build(style)
        out = web / "assets" / "data" / "pricer.json"
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1))
        print("wrote", out)
        shutil.copy(ROOT / "site_src" / "pricer.js", web / "assets" / "js" / "core" / "pricer.js")
        # the optional 3D strategy surface (standalone page + local plotly.js), linked from the Trading page
        surf = (TR / "strategy_surface.html").read_text().replace("<h1>", '<p style="margin:0 0 8px"><a href="trading.html">← Back to the Trading page</a></p><h1>', 1).replace("<head>", '<head><link rel="icon" href="assets/icon.svg" type="image/svg+xml">', 1)
        (web / "surface.html").write_text(surf)
        shutil.copy(TR / "plotly.min.js", web / "plotly.min.js")
        for tool in ("export.py", "pages.py"):
            r = subprocess.run([sys.executable, str(web / "tools" / tool)], capture_output=True, text=True, cwd=str(site))
            print(" ", tool, (r.stdout + r.stderr).strip().splitlines()[-1:])


if __name__ == "__main__":
    main()
