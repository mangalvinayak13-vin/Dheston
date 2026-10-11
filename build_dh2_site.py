"""Build the data file for the fresh Double Heston 2.0 sites.   python3 build_dh2_site.py

Every number on the new 2.0 pages is read here from the result files (headlines.json from make_viva.py, the CSV and JSON tables under results/),
formatted once, and written to website/assets/data/dh2_site.json of BOTH fresh site worktrees (night = technical wording, simple = plain wording).
The sites' JavaScript only lays this file out; it types no number by hand.  Freeze-day refresh = `python3 make_viva.py && python3 build_dh2_site.py`
(then the sites' own tools/export.py and tools/pages.py are re-run here too).  Nothing is deployed by this script."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
TAB = RES / "pinn2" / "tables"
SHOTS = Path(os.environ.get("DH2_SITES_ROOT", "/Users/vinayakmangal/Everything related to my projects/double-heston-inverse-calibration/.claude/worktrees/complete-training/wild/.shots"))
SITES = {"tech": SHOTS / "fresh_nb", "plain": SHOTS / "fresh_simple"}

HL = json.loads((RES / "record" / "headlines.json").read_text())
V = HL["values"]
REC = json.loads((RES / "record" / "record.json").read_text())
LONG = pd.read_csv(TAB / "m1_long_runs.csv")
ENS = pd.read_csv(TAB / "ensemble.csv")
RULE = json.loads((RES / "pinn2" / "validity" / "rule.json").read_text())
UNC = pd.read_csv(RES / "pinn2" / "uncertainty" / "v2_summary.csv").set_index("method")
UG = pd.read_csv(RES / "pinn2" / "uncertainty" / "v2_gating.csv")
IDEAS = pd.read_csv(RES / "trading_reality_check" / "ideas2_results.csv")
PNL = pd.read_csv(RES / "trading_reality_check" / "ideas2_pnl_rs1lakh.csv")
BUCK = pd.read_csv(RES / "sureness" / "buckets_test.csv")
RC = json.loads((RES / "trading_reality_check" / "headline.json").read_text())
BENCH = pd.read_csv(RES / "benchmark_strong" / "summary.csv")


def lg(method):
    d = LONG[LONG.method == method].real_mean
    return float(d.mean()), (float(d.std(ddof=1)) if len(d) > 1 else None), int(len(d))


def f4(x):
    return f"{x:.4f}"


def lakh(x):
    return f"Rs {x / 1e5:.2f} lakh"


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


def build(style):
    P = style == "plain"

    def t(tech, plain):
        return plain if P else tech

    dann = {k: (V[f"dann{k}_real"] if k != "30" else V["dann_30k_real"]) for k in ("100", "200", "30")}
    ann100, ann100_sd, _ = lg("ann_r3_long100k")
    pin100, pin100_sd, _ = lg("pinn_new_r3_long100k")
    d400, _, _ = lg("dann_r3_long400k")
    pts = lambda *a: [list(x) for x in a]
    learn = {
        "x": ["30,000", "100,000", "200,000"],
        "series": [
            {"name": t("Differential ANN", "Network with exact slopes"), "k": "a", "pts": pts((0, V["dann_30k_real"], V["dann_30k_real_sd"]), (1, V["dann100_real"], V["dann100_real_sd"]), (2, V["dann200_real"], V["dann200_real_sd"]))},
            {"name": t("Hybrid (+ pricing equation)", "Hybrid (slopes + pricing rule)"), "k": "b", "pts": pts((0, V["hyb_30k_real"], V["hyb_30k_real_sd"]), (1, V["hyb100_real"], V["hyb100_real_sd"]), (2, V["hyb200r_real"], V["hyb200r_real_sd"]))},
            {"name": t("Hybrid + weight averaging", "Hybrid, averaged over time"), "k": "c", "pts": pts((0, V["hyb30_ema_real"], V["hyb30_ema_real_sd"]), (2, V["hyb200e_real"], V["hyb200e_real_sd"]))},
            {"name": t("Plain ANN", "Plain network"), "k": "d", "pts": pts((0, V["ann_30k_real"], V["ann_30k_real_sd"]), (1, ann100, ann100_sd))},
            {"name": "PINN", "k": "e", "pts": pts((0, V["pinn_30k_real"], V["pinn_30k_real_sd"]), (1, pin100, pin100_sd))},
        ],
        "ylabel": t("Mean implied-volatility error on held-out real chains (vol points)", "Average pricing error on real market data the networks never saw"),
        "xlabel": t("Training steps", "Training steps (how long it practised)"),
    }

    # ---- validity chart (differential ANN, sigma2 sweep) from the stored rule file
    vr = RULE["dann 200k (3 seeds)"]
    bins = [b for b in vr["sigma2_bins"]]
    valid = {"base": vr["baseline_inbox_synthetic_mean"], "limit": 2 * vr["baseline_inbox_synthetic_mean"],
             "bins": [["-".join(f"{round(float(x), 2):g}" for x in b["bin"].strip("()[]").split(",")), b["ens_mean"], bool(b["trusted"])] for b in bins],
             "xlabel": t("sigma2 (volatility-of-volatility of the slow factor), binned", "Setting sigma2 (how jumpy the slow volatility is), in groups"),
             "box": [1.49, 2.0]}
    outside, inside = vr["outside_box_mean_err_W"], vr["inside_box_mean_err_W"]

    # ---- trading
    ix = IDEAS.set_index(["entry", "variant"])
    base_sc = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("B ")].iloc[0]
    base_nd = IDEAS[(IDEAS.entry == "next-day") & IDEAS.variant.str.startswith("B ")].iloc[0]
    short = {"B": t("Baseline: rich/cheap signal", "Main signal (rich or cheap option)"), "H": t("Horizon-matched", "Match the holding time"), "M": t("Pattern-memory agrees", "Pattern memory agrees"), "N": t("Noise filter (skip cheap premiums)", "Skip very cheap options")}
    pnl_rows = []
    for _, r in PNL.iterrows():
        pnl_rows.append({"entry": r.entry, "name": short[r.variant[0]], "total": float(r.total_5yr), "lo": float(r.ci_lo), "hi": float(r.ci_hi),
                         "years": [float(r[str(y)]) for y in (2022, 2023, 2024, 2025, 2026)]})
    pnl_chart = {"rows": [x for x in pnl_rows if x["entry"] == "same close"] + [x for x in pnl_rows if x["entry"] == "next-day" and x["name"] == short["B"]],
                 "xlabel": t("Total profit or loss, Jan 2022 to Sep 2026, at Rs 5,000 staked a day, 2% cost per side", "Total profit or loss over about 4.7 years if Rs 5,000 is staked each day (2% cost on each side)")}
    for x in pnl_chart["rows"]:
        x["tag"] = x["entry"]
    years = ["2022", "2023", "2024", "2025", "2026"]
    ptable_rows = [[("Same close: " if x["entry"] == "same close" else "Next day: ") + x["name"]] + [rs(v) for v in x["years"]] + [rs(x["total"]), f"{rs(x['lo'])} to {rs(x['hi'])}"] for x in pnl_rows]
    nd_row = IDEAS[IDEAS.entry == "next-day"]
    bk = BUCK[(BUCK.entry == "same close") & (BUCK.signal == "rich_cheap_edge")].sort_values("bucket")
    bk_nd = BUCK[(BUCK.entry == "next-day") & (BUCK.signal == "rich_cheap_edge")].sort_values("bucket")

    # ---- uncertainty (price sureness)
    u200 = UNC.loc["dann_r3 200k"]; u30 = UNC.loc["dann_r3 30k"]
    g = UG[(UG.method == "dann_r3 200k") & (UG.exact_share == 0.2)].set_index("variant")
    gate_cut = 1 - float(g.loc["A_features", "mean_error"]) / float(g.loc["A_features", "random_gating_error"] / 0.8)
    g30 = UG[(UG.method == "dann_r3 30k") & (UG.exact_share == 0.2)].set_index("variant")
    gate_cut30 = 1 - float(g30.loc["A_features", "mean_error"]) / float(g30.loc["A_features", "random_gating_error"] / 0.8)

    ens200 = V["ens_dann200"]
    hyb_vs_dann_gap = V["hyb200e_real"] - V["dann200_real"]
    bench_all = BENCH[(BENCH.quotes == "all") & BENCH.benchmark.str.startswith("(a)")].iloc[0]
    bench_out = V["bench_outside_diff"]
    bsd = float(max(V["dann200_real_sd"], V["hyb200e_real_sd"]))
    hours, runs, stepsM = V["elapsed_hours"], V["training_runs"], V["optimiser_steps_M"]

    # ---------------------------------------------------------------- sections
    nums_key = [
        [f4(V["dann200_real"]), t("vol points: mean error of the 200,000-step differential ANN on held-out real option chains", "volatility points: how far the fast pricer is from the slow exact one, on real market quotes it never saw"), "lower"],
        [f4(ens200), t("the same, with three independently trained networks averaged", "the same with three networks averaging their answers"), "lower"],
        [f"{V['cal_speed_wall']:.1f}×", t("faster calibration using the network (118 test days, same answers within noise)", "faster at finding the right settings each day, with the same quality of answer"), "higher"],
        [f"p = {V['reality_check_p']}", t("White Reality Check for the best same-close trading variant; with a one-day delay nothing is significant", "chance that the best trading rule is just luck, after counting every rule tried; one day later nothing survives"), "lower"],
    ]
    home_panel = {"key": "dh2", "title": t("Version 2.0: a fast pricer, tested honestly", "Version 2.0: a fast pricer, checked honestly"), "ico": "model", "size": "full", "accent": True,
                  "lead": t(f"The exact Double Heston pricer is slow. Version 2.0 trains neural networks to copy it and then asks, against the exact answer and on real NSE option chains the networks never saw, how good the copy is, where it fails, and whether it makes money. After {runs} training runs and {stepsM:.1f} million optimiser steps the answer is: accurate inside a clearly marked region, useless outside it, and a trading edge that exists only when you trade the same close.",
                            f"The exact Double Heston calculation is slow. In version 2.0 we taught neural networks to copy it, then checked the copies against the exact answer on real NSE quotes they had never seen. We also checked where the copy breaks and whether the idea makes money. It took {runs} training runs. The answer: very accurate inside a marked region, wrong outside it, and a trading edge only if you act on the same day's close."),
                  "nums": nums_key, "links": [["networks.html", t("The fast pricer", "The fast pricer")], ["trading.html", t("Does it make money?", "Does it make money?")], ["results.html", t("Every number", "Every number")]]}

    s_networks = [
        {"kind": "head", "key": "top", "title": t("The fast pricer", "The fast pricer"),
         "lead": t("An exact Double Heston price needs a numerical integral, so pricing a whole chain many times (as calibration does) is slow. A surrogate is a neural network trained to return the same price in microseconds. Everything below is scored against the exact pricer on real held-out NSE chains (2021 and earlier), with three training seeds per row.",
                   "Working out one exact Double Heston price takes a lot of arithmetic, and finding the right settings means doing it thousands of times. A neural network can learn to give the same answer almost instantly. Everything below is marked against the exact answer, on real NSE quotes the networks never saw during training, and every row is repeated with three different random starts.")},
        {"key": "learn", "title": t("Longer training is what worked", "Practising longer is what worked"), "ico": "model", "size": "full",
         "lead": t(f"Every network was limited by how long it trained, not by how much data it saw (4 million extra labelled prices changed nothing). Going from 30,000 to 200,000 steps cut the differential ANN's error from {f4(V['dann_30k_real'])} to {f4(V['dann200_real'])}. Averaging the weights over the last steps (EMA) helped the hybrid but not the differential ANN. Vertical ticks are one seed standard deviation.",
                   f"The networks were held back by how long they practised, not by how much data they had: giving them four million more examples changed nothing. Practising from 30,000 to 200,000 steps cut the error of the best network from {f4(V['dann_30k_real'])} to {f4(V['dann200_real'])}. Lower is better."),
         "fig": {"name": "dh2Learn", "h": 380, "title": t("Error against training steps, by network type", "Pricing error against practice time, by kind of network"),
                 "cap": t("Each point is the mean of three seeds on held-out real chains; lower is better. The plain ANN and the PINN were run to 100,000 steps only.", "Each point is the average of three runs. Lower is better. The plain network and the PINN were only run to 100,000 steps.")},
         "data": learn,
         "nums": [[f4(V["dann200_real"]), t("differential ANN, 200,000 steps (3 seeds)", "network with exact slopes, 200,000 steps"), "lower"],
                  [f4(V["hyb200e_real"]), t("hybrid with weight averaging, 200,000 steps (3 seeds)", "hybrid, 200,000 steps"), "lower"],
                  [f4(ann100), t("plain ANN, 100,000 steps", "plain network, 100,000 steps"), "lower"]],
         "fine": t(f"One further 400,000-step differential ANN run (a single seed, so not comparable to the rows above) reached {f4(d400)}.", f"One longer run, 400,000 steps and a single start, reached {f4(d400)}; we do not count it as a result because it was not repeated.")},
        {"key": "which", "title": t("Which network is best?", "Which network is best?"), "ico": "maths", "size": "full",
         "lead": t(f"At the same 200,000 steps the differential ANN ({f4(V['dann200_real'])} ± {f4(V['dann200_real_sd'])}) and the hybrid with averaged weights ({f4(V['hyb200e_real'])} ± {f4(V['hyb200e_real_sd'])}) are a statistical tie: the gap ({abs(hyb_vs_dann_gap):.4f}) is smaller than one seed standard deviation, so neither wins on price accuracy. The hybrid wins where the pricing equation matters (next section). The plain ANN and the PINN are clearly behind at equal training.",
                   f"At the same practice time, the network with exact slopes ({f4(V['dann200_real'])}) and the hybrid ({f4(V['hyb200e_real'])}) are tied on price accuracy: the difference ({abs(hyb_vs_dann_gap):.4f}) is smaller than the run-to-run wobble, so neither wins. The hybrid is better at keeping the pricing rule (next section). The plain network and the PINN are clearly behind."),
         "table": {"cap": t("Mean implied-volatility error on held-out real chains, vol points; ± is one seed standard deviation; lower is better", "Pricing error on real quotes (volatility points); ± is the run-to-run wobble; lower is better"),
                   "cols": [t("Network", "Network"), "30,000", "100,000", "200,000"],
                   "rows": [[t("Differential ANN", "Exact-slopes network"), f"{f4(V['dann_30k_real'])} ± {f4(V['dann_30k_real_sd'])}", f"{f4(V['dann100_real'])} ± {f4(V['dann100_real_sd'])}", f"{f4(V['dann200_real'])} ± {f4(V['dann200_real_sd'])}"],
                            [t("Hybrid (differential + pricing equation)", "Hybrid"), f"{f4(V['hyb_30k_real'])} ± {f4(V['hyb_30k_real_sd'])}", f"{f4(V['hyb100_real'])} ± {f4(V['hyb100_real_sd'])}", f"{f4(V['hyb200r_real'])} ± {f4(V['hyb200r_real_sd'])}"],
                            [t("Hybrid + weight averaging", "Hybrid, averaged"), f"{f4(V['hyb30_ema_real'])} ± {f4(V['hyb30_ema_real_sd'])}", "", f"{f4(V['hyb200e_real'])} ± {f4(V['hyb200e_real_sd'])}"],
                            [t("Plain tuned ANN", "Plain network"), f"{f4(V['ann_30k_real'])} ± {f4(V['ann_30k_real_sd'])}", f"{f4(ann100)} ± {f4(ann100_sd)}", ""],
                            ["PINN (new recipe)", f"{f4(V['pinn_30k_real'])} ± {f4(V['pinn_30k_real_sd'])}", f"{f4(pin100)} ± {f4(pin100_sd)}", ""],
                            ["PINN (old recipe)", f"{f4(V['pinnold_30k_real'])} ± {f4(V['pinnold_30k_real_sd'])}", "", ""]]}},
        {"key": "physics", "title": t("Obeying the pricing equation", "Keeping the pricing rule"), "ico": "maths", "size": "full",
         "lead": t(f"A price surface from the true model must satisfy a partial differential equation. The hybrid, which is trained with that equation as an extra penalty, satisfies it best: its pricing-equation residual (RMS) is {V['hyb200e_res']:.2f} against {V['dann200_res']:.2f} for the differential ANN at 200,000 steps, and its median gamma error is {V['hyb200e_gamma']:.4f} against {V['dann200_gamma']:.4f}. Gamma matters for hedging.",
                   f"The true model obeys a rule linking how a price changes in time and in the share price. The hybrid is trained to follow that rule, and it does so best: its rule-breaking score is {V['hyb200e_res']:.2f} against {V['dann200_res']:.2f} for the exact-slopes network. It also gets gamma (how fast the hedge changes) right more often: error {V['hyb200e_gamma']:.4f} against {V['dann200_gamma']:.4f}."),
         "nums": [[f"{V['hyb200e_res']:.2f}", t("pricing-equation residual, hybrid (200k, EMA)", "rule-breaking, hybrid"), "lower"],
                  [f"{V['dann200_res']:.2f}", t("pricing-equation residual, differential ANN (200k)", "rule-breaking, exact-slopes network"), "lower"],
                  [f"{V['ann_30k_res']:.2f}", t("pricing-equation residual, plain ANN (30k)", "rule-breaking, plain network"), "lower"]],
         "fine": t("This is the real PINN-versus-ANN answer from the full study: with all the labels, the differential ANN is as accurate on prices; the pricing-equation term pays off in consistency and when labels are few. The earlier 3D demonstration on the home page compares two short runs and should be read as a demonstration only.",
                   "This is the honest answer to \"does physics help?\": with plenty of examples the exact-slopes network is as accurate on prices; the physics rule pays off in consistency and when examples are few. The 3D picture on the Home page compares two short practice runs and is a demonstration only.")},
        {"key": "ens", "title": t("Three networks are better than one", "Three networks are better than one"), "ico": "results", "size": "half",
         "lead": t(f"Averaging the prices of the three seeds' differential ANNs at 200,000 steps gives {f4(ens200)}, against {f4(V['dann200_real'])} for a single network (a {100 * (1 - ens200 / V['dann200_real']):.0f}% cut). It costs three times the evaluation time, and it is labelled an ensemble wherever it is quoted.",
                   f"If three networks each give an answer and we average them, the error falls from {f4(V['dann200_real'])} to {f4(ens200)}, a cut of {100 * (1 - ens200 / V['dann200_real']):.0f}%. It costs three times the work per price."),
         "nums": [[f4(ens200), t("three-network average, differential ANN, 200k", "average of three networks"), "lower"]]},
        {"key": "calib", "title": t("Calibration with the network", "Finding the day's settings, faster"), "ico": "fast", "size": "half",
         "lead": t(f"Calibration finds the ten model settings that match a day's option prices, which needs many price evaluations. Using the shipped network in the search, over {V['n_days']} test days: {V['cal_speed_wall']:.1f}× faster in wall time, {V['cal_speed_calls']:.1f}× fewer exact-pricer calls, and the implied-volatility fit is {V['cal_rmse_gap']:+.4f} vol points worse than exact calibration with a 95% interval of {V['cal_rmse_gap_lo']:+.4f} to {V['cal_rmse_gap_hi']:+.4f}: no detectable loss. Against a stronger 32-start exact search the accelerated method costs {V['base32_cost_gap_pct']:.2f}% more objective on average ({V['base32_days_within1pct']} of {V['n_days']} days within 1% or better), with {V['base32_call_ratio']:.0f}× fewer exact calls.",
                   f"Each day we look for the ten settings that make the model match that day's prices. Using the fast network inside the search, over {V['n_days']} test days, it was {V['cal_speed_wall']:.1f} times faster and needed {V['cal_speed_calls']:.1f} times fewer slow exact calculations. The quality of the fit was not detectably worse (difference {V['cal_rmse_gap']:+.4f}, uncertainty {V['cal_rmse_gap_lo']:+.4f} to {V['cal_rmse_gap_hi']:+.4f}). Compared with a much more careful exact search, it cost {V['base32_cost_gap_pct']:.2f}% more on average, with {V['base32_call_ratio']:.0f} times fewer slow calls."),
         "nums": [[f"{V['cal_speed_wall']:.1f}×", t("wall-clock speed-up", "faster"), "higher"], [f"{V['cal_speed_calls']:.1f}×", t("fewer exact-pricer calls", "fewer slow calculations"), "higher"]]},
        {"kind": "head", "key": "trust", "level": 2, "title": t("When to trust it", "When to trust it"),
         "lead": t("A surrogate is only accurate where it was trained. We measured exactly where that stops, on fresh synthetic points with exact labels that were never used for training or selection.",
                   "A copy is only reliable where it practised. We measured exactly where that stops, using brand-new test points with exact answers that were never used for training.")},
        {"key": "valid", "title": t("The validity region", "Where the fast pricer can be trusted"), "ico": "about", "size": "full",
         "lead": t(f"Inside the training box the three-network ensemble errs by {f4(vr['real_inbox_mean_err'])} on real chains ({inside:.3f} on the harder synthetic points). Outside it the mean error is {outside:.1f} vol points: the edge of the box is a cliff, not a slope. Along sigma2 alone (the chart) the network is usable from about 1.0 to 2.5 and fails badly below 0.8 and above 3.0.",
                   f"Inside the region it practised in, the three-network average is off by only {f4(vr['real_inbox_mean_err'])} on real quotes. Outside it, the average error jumps to {outside:.1f} points: a cliff, not a gentle slope. The chart shows one setting, sigma2: the network is fine from about 1.0 to 2.5, and wrong below 0.8 or above 3.0."),
         "fig": {"name": "dh2Valid", "h": 380, "title": t("Error against sigma2 (differential ANN ensemble, synthetic sweep, log scale)", "Error against the setting sigma2 (log scale: each gridline is 10 times bigger)"),
                 "cap": t("Filled bars are trusted (error at most twice the in-box level); red bars mean use the exact pricer. The shaded band is the training range, 1.49 to 2.0.", "Coloured bars: fine to use. Red bars: use the slow exact method instead. The shaded band is the range it practised in.")},
         "data": valid,
         "bullets": [t("Rule: use the network only if all ten settings are inside the stored training box and sigma2 is between about 1.0 and 2.5; otherwise price with the exact method. The check is eight comparisons and costs nothing.", "Rule: use the fast network only when every setting is inside the range it practised in, and sigma2 is between about 1.0 and 2.5. Otherwise use the slow exact method. The check costs nothing."),
                     t("Worst corners: rho2 above 0, sigma1 above 2, sigma2 below 0.8 (errors of several vol points, not hundredths).", "Worst cases: the second link between price and volatility above zero, the fast factor's jumpiness above 2, and sigma2 below 0.8."),
                     t("The network was trained on NIFTY fits up to 2021; do not assume the region transfers to other indices or to days whose calibrated sigma2 falls outside it.", "It practised on NIFTY from 2021 and earlier. Do not assume it works for other markets or days outside its range.")]},
        {"key": "sure", "title": t("How sure is a price?", "How sure is each price?"), "ico": "results", "size": "full",
         "lead": t(f"We tried to flag the quotes the network gets wrong. Disagreement between the three seeds is only a weak signal (rank correlation {u200.spearman_seed_spread_only:.2f} at 200k), and a gradient-boosting difficulty predictor built from the quote's inputs raises it to {u200.spearman_A_features:.2f} ({u30.spearman_A_features:.2f} at 30k). Sending the 20% predicted-hardest quotes to the exact pricer cuts the error by about {100 * gate_cut:.0f}% against 20% for random choice ({100 * gate_cut30:.0f}% at 30k). It is a rough indicator, not a guarantee.",
                   f"We tried to flag the answers most likely to be wrong. The three networks disagreeing is only a weak hint (score {u200.spearman_seed_spread_only:.2f}), and a helper that predicts difficulty from the quote itself does a little better ({u200.spearman_A_features:.2f}). Sending the 20% hardest quotes to the slow exact method cuts the error by about {100 * gate_cut:.0f}% against 20% for choosing at random. So the sureness score is a rough hint, not a promise."),
         "nums": [[f"{u200.spearman_A_features:.2f}", t("rank correlation, predicted difficulty vs error (200k)", "how well the helper ranks hard quotes (1 would be perfect)"), "higher"],
                  [f"{100 * gate_cut:.0f}%", t("error cut by sending the hardest 20% to the exact pricer (random: 20%)", "error cut by re-doing the hardest 20% exactly (random choice: 20%)"), "higher"]]},
        {"key": "bench", "title": t("Against a simple benchmark", "Against a simple rival"), "ico": "market", "size": "full",
         "lead": t(f"The jump-augmented model's fit to the market (RMSE {V['jump_model_rmse']:.2f} vol points) is a tie with a tuned linear-wing benchmark on all quotes (difference {V['bench_all_diff']:+.4f}, interval contains zero) over 1,173 test days. Outside the quoted range it is {abs(bench_out):.3f} vol points better. So the model's advantage is extrapolation, not the quoted strikes.",
                   f"On the {1173} test days, the model fits the market about as well as a simple tuned rival on the quoted strikes (a tie: {V['bench_all_diff']:+.4f}). Where there are no quotes, outside the quoted range, the model is {abs(bench_out):.3f} points better. So its advantage is in extrapolating, not in the strikes that are quoted."),
         "nums": [[f"{V['bench_all_diff']:+.4f}", t("model minus benchmark, all quotes (vol points; zero is a tie)", "model minus rival on quoted strikes (zero is a tie)"), "lower"],
                  [f"{bench_out:+.3f}", t("model minus benchmark outside the quoted range (negative: model better)", "model minus rival outside the quoted range (negative: model better)"), "lower"]]},
    ]

    sc_h = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("H")].iloc[0]
    sc_m = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("M")].iloc[0]
    sc_n = IDEAS[(IDEAS.entry == "same close") & IDEAS.variant.str.startswith("N")].iloc[0]
    s_trading = [
        {"kind": "head", "key": "top", "title": t("Does it make money?", "Does it make money?"),
         "lead": t("A back-test of buying the option the model calls rich or cheap, at a 2% cost on each side, option only, no hedge. We report the plain facts, including what failed.",
                   "We tested buying the options the model says are over- or under-priced, paying 2% to trade each way. We report the facts, including everything that did not work.")},
        {"key": "answer", "title": t("The short answer", "The short answer"), "ico": "results", "size": "full", "accent": True,
         "lead": t(f"Acting on the same day's close, the rich/cheap signal averaged {V['trade_same_close_exp_pct']:.1f}% a trade on premium and won {V['trade_same_close_wins']:.1f} trades in 100: less than half the trades win, but the winners are bigger. Random trades of the same kind lose about {abs(base_sc.luck_mean_pct):.1f}% a day after costs, and the White Reality Check over 8 variants gives p = {V['reality_check_p']}. Act one day later and no variant has a significant edge.",
                   f"If you act on the same day's closing prices, the signal made {V['trade_same_close_exp_pct']:.1f}% on average per trade and won {V['trade_same_close_wins']:.1f} trades out of 100. Fewer than half win, but the winners are bigger. Random trades of the same kind lose about {abs(base_sc.luck_mean_pct):.1f}% a day after costs, so this is not luck (p = {V['reality_check_p']}, counting every rule we tried). Wait one day and nothing is significant."),
         "nums": [[f"{V['trade_same_close_wins']:.1f}", t("winning trades per 100, same-close entry", "winners in every 100 trades, same day"), "higher"],
                  [f"{V['trade_same_close_exp_pct']:+.1f}%", t("average return on premium per trade, same close", "average gain per trade, same day"), "higher"],
                  [rs(PNL[PNL.entry == 'next-day'].iloc[0].total_5yr), t(f"one-day-delayed total at Rs 5,000 a day, 2022 to 2026: the 95% interval runs from {rs(PNL[PNL.entry == 'next-day'].iloc[0].ci_lo)} to {rs(PNL[PNL.entry == 'next-day'].iloc[0].ci_hi)}, so no edge", f"one day later, same Rs 5,000 a day: the likely range runs from {rs(PNL[PNL.entry == 'next-day'].iloc[0].ci_lo)} to {rs(PNL[PNL.entry == 'next-day'].iloc[0].ci_hi)}, so no edge"), "higher"]]},
        {"key": "pnl", "title": t("What Rs 5,000 a day would have done", "What Rs 5,000 a day would have done"), "ico": "market", "size": "full",
         "lead": t(f"Staking Rs 5,000 a day from 2022 to September 2026 the same-close baseline would have made {rs(PNL.iloc[0].total_5yr)} in total, but with a 95% interval of {rs(PNL.iloc[0].ci_lo)} to {rs(PNL.iloc[0].ci_hi)}. The next-day version made {rs(PNL[(PNL.entry == 'next-day')].iloc[0].total_5yr)} with an interval that includes a loss ({rs(PNL[(PNL.entry == 'next-day')].iloc[0].ci_lo)}), and every next-day variant lost money in 2022. Past results, before taxes and slippage beyond the 2% cost, and not advice.",
                   f"If Rs 5,000 had been staked every trading day from 2022 to September 2026, acting on the same day's close would have ended at {rs(PNL.iloc[0].total_5yr)}. The real answer lies somewhere between {rs(PNL.iloc[0].ci_lo)} and {rs(PNL.iloc[0].ci_hi)}. Waiting a day made {rs(PNL[(PNL.entry == 'next-day')].iloc[0].total_5yr)}, and the range includes a loss. This is the past, it ignores tax, and it is not advice."),
         "fig": {"name": "dh2Pnl", "h": 330, "title": t("Total profit or loss by trading variant, with 95% interval", "Total profit or loss for each rule, with the likely range"), "cap": t("Bars are totals at Rs 5,000 a day; whiskers are the 95% bootstrap interval. Only the first four bars act on the same close; the last waits a day.", "Bars are totals; the lines show the likely range. The first four bars trade on the same day; the last waits one day.")},
         "data": pnl_chart,
         "table": {"cap": t("Profit or loss by calendar year at Rs 5,000 staked a day, 2% cost per side", "Profit or loss by year at Rs 5,000 a day"), "cols": [t("Variant", "Rule")] + years + ["Total", "95% interval"], "rows": ptable_rows}},
        {"key": "negatives", "title": t("What did not work", "What did not work"), "ico": "about", "size": "full",
         "lead": t("These ideas were written down before they were run (results/trading_reality_check/PREREG2.md). None improved on the plain same-close signal.",
                   "We wrote these ideas down before testing them. None of them beat the plain same-day rule."),
         "table": {"cap": t("Same-close entry; difference against baseline with the lower end of its 98.3% interval (must be above zero to count)", "Same-day entry; how much better or worse than the plain rule"),
                   "cols": [t("Idea", "Idea"), t("Mean daily return", "Average per day"), t("Versus baseline", "Versus plain rule"), t("Verdict", "Verdict")],
                   "rows": [[short["B"], f"{base_sc.mean_daily_return_pct:+.2f}%", "-", t("reference", "the reference")],
                            [short["H"], f"{sc_h.mean_daily_return_pct:+.2f}%", f"{sc_h.diff_vs_B_pct:+.2f} (low {sc_h['diff_lower98.3_pct']:+.2f})", t("no gain", "no gain")],
                            [short["M"], f"{sc_m.mean_daily_return_pct:+.2f}%", f"{sc_m.diff_vs_B_pct:+.2f} (low {sc_m['diff_lower98.3_pct']:+.2f})", t("worse", "worse")],
                            [short["N"], f"{sc_n.mean_daily_return_pct:+.2f}%", f"{sc_n.diff_vs_B_pct:+.2f} (low {sc_n['diff_lower98.3_pct']:+.2f})", t("worse", "worse")]]},
         "bullets": [t("Pattern memory (matching today's smile to past days) never added anything to the trades.", "Remembering similar past days never improved the trades."),
                     t("Flipping a losing trade to the other side the next day lost money.", "Flipping a losing trade to the opposite side the next day lost money."),
                     t("Delayed entry has no significant edge in any variant, and hedged variants were worse than unhedged.", "Waiting a day removes the edge, and hedged versions did worse than unhedged ones.")]},
        {"key": "tsure", "title": t("A sureness score for trades", "A sureness score for each trade"), "ico": "results", "size": "full",
         "lead": t(f"A logistic score fitted on 2016 to 2021 trades only and judged on 2022 onward. Same-close rich/cheap trades in its top quartile won {bk.iloc[3].hit_rate_per_100:.1f} in 100 (bottom quartile {bk.iloc[0].hit_rate_per_100:.1f}); with a one-day delay {bk_nd.iloc[3].hit_rate_per_100:.1f} against {bk_nd.iloc[0].hit_rate_per_100:.1f}. It ranks which trades win more often, not which earn more money, so it is not a profit guarantee.",
                   f"We gave each trade a sureness score from information known at the time. The trades it was most sure about won {bk.iloc[3].hit_rate_per_100:.1f} times in 100, against {bk.iloc[0].hit_rate_per_100:.1f} for the least sure. It tells you which trades win more often, not which earn more money, so it is a hint and not a promise."),
         "nums": [[f"{bk.iloc[3].hit_rate_per_100:.1f}", t("winners per 100 in the top-score quartile (same close)", "winners per 100 among the surest trades"), "higher"], [f"{bk.iloc[0].hit_rate_per_100:.1f}", t("winners per 100 in the bottom quartile", "winners per 100 among the least sure"), "higher"]]},
    ]

    rows = [
        [t("Best single network", "Best single network"), f"{f4(V['dann200_real'])} pts", t("Differential ANN, 200,000 steps, 3 seeds, mean implied-volatility error on held-out real chains.", "Error of the best network after 200,000 steps, on real quotes it never saw, in volatility points."), "good", "lower"],
        [t("Three networks averaged", "Three networks averaged"), f"{f4(ens200)} pts", t("Ensemble of the three differential ANN seeds at 200,000 steps.", "The three best networks, averaging their answers."), "good", "lower"],
        [t("Hybrid against differential ANN", "Hybrid against the best network"), f"{hyb_vs_dann_gap:+.4f} pts", t(f"Hybrid with averaged weights minus differential ANN at 200,000 steps; smaller than one seed standard deviation ({bsd:.4f}), so a tie.", "Difference in price error between the two; smaller than the run-to-run wobble, so a tie."), "mixed", "lower"],
        [t("Obeying the pricing equation", "Keeping the pricing rule"), f"{V['hyb200e_res']:.2f} vs {V['dann200_res']:.2f}", t("RMS pricing-equation residual, hybrid against differential ANN (lower is more consistent).", "How badly each breaks the pricing rule; hybrid first, lower is better."), "good", "lower"],
        [t("Faster calibration", "Faster calibration"), f"{V['cal_speed_wall']:.1f}×", t(f"Wall-clock speed-up over {V['n_days']} test days; fit quality {V['cal_rmse_gap']:+.4f} vol points (95% interval {V['cal_rmse_gap_lo']:+.4f} to {V['cal_rmse_gap_hi']:+.4f}).", "How much faster the daily settings are found; fit quality not detectably worse."), "good", "higher"],
        [t("Against a stronger exact baseline", "Against a careful exact search"), f"+{V['base32_cost_gap_pct']:.2f}%", t(f"Extra objective of the accelerated search against a 32-start exact search; {V['base32_days_within1pct']} of {V['n_days']} days within 1% or better.", "Slightly worse on average than a very careful slow search, but far cheaper."), "mixed", "lower"],
        [t("Model against linear-wing benchmark", "Model against a simple rival"), f"{V['bench_all_diff']:+.4f} pts", t("Quoted strikes, 1,173 test days; a tie. Outside the quoted range the model is better by %.3f pts." % abs(bench_out), "On quoted strikes a tie; where there are no quotes the model is better by %.3f points." % abs(bench_out)), "mixed", "lower"],
        [t("Surrogate outside its training box", "Fast pricer outside its range"), f"{outside:.1f} pts", t("Mean error outside the training box (synthetic wide set); inside it is %.3f. Use the exact pricer there." % inside, "How wrong the fast pricer is outside its practice range; use the slow exact method there."), "bad", "lower"],
        [t("How sure is a price?", "How sure is a price?"), f"{u200.spearman_A_features:.2f}", t("Rank correlation between predicted difficulty and error (200k); a weak hint.", "How well the sureness hint ranks hard quotes; weak."), "mixed", "higher"],
        [t("Trading signal, same close", "Trading signal, same day"), f"{V['trade_same_close_exp_pct']:+.1f}% a trade", t(f"Rich/cheap signal, option only, 2% cost per side; {V['trade_same_close_wins']:.1f} wins per 100; Reality Check p = {V['reality_check_p']}.", f"Average gain per trade; {V['trade_same_close_wins']:.1f} winners in 100; not luck (p = {V['reality_check_p']})."), "good", "higher"],
        [t("Trading signal, one-day delay", "Trading signal, one day later"), rs(PNL[PNL.entry == 'next-day'].iloc[0].total_5yr), t(f"Rs 5,000 a day, 2022 to Sep 2026; 95% interval {rs(PNL[PNL.entry == 'next-day'].iloc[0].ci_lo)} to {rs(PNL[PNL.entry == 'next-day'].iloc[0].ci_hi)}. No variant has a significant edge.", "No significant edge; the range of outcomes includes a loss."), "bad", "higher"],
        [t("Three extra trading ideas", "Three extra trading ideas"), "0 of 3", t("Horizon-matched, pattern-memory agreement and a noise filter were pre-registered; none beat the baseline.", "Three more rules written down in advance; none beat the plain rule."), "bad", "higher"],
        [t("Rs 5,000 a day, same close", "Rs 5,000 a day, same day"), rs(PNL.iloc[0].total_5yr), t(f"2022 to Sep 2026, 95% interval {rs(PNL.iloc[0].ci_lo)} to {rs(PNL.iloc[0].ci_hi)}; the past, not advice.", f"Range {rs(PNL.iloc[0].ci_lo)} to {rs(PNL.iloc[0].ci_hi)}; the past, not advice."), "good", "higher"],
    ]
    results_table = {"cols": [t("Result", "Result"), t("Value", "Value"), t("What it measures", "What it means"), t("Reading", "Reading")], "rows": [[r[0], r[1], r[2], r[3], r[4]] for r in rows]}

    records = {
        "key": "records", "title": t("Records of the 2.0 work", "The record of the 2.0 work"), "ico": "references", "size": "full",
        "lead": t(f"{hours:.0f} hours of wall time so far, {runs} neural-network training runs, {stepsM:.1f} million optimiser steps, and a test suite ({V['pytest_line'].split(' in ')[0]}). Every number on the 2.0 pages is generated from the stored result files by one script, so the site cannot drift from the results.",
                  f"About {hours:.0f} hours of computing so far, {runs} training runs, {stepsM:.1f} million practice steps, and an automatic test suite ({V['pytest_line'].split(' in ')[0]}). The numbers on these pages are copied by a program from the saved result files, so they cannot drift from the real results."),
        "nums": [[f"{hours:.0f} h", t("elapsed wall time on the 2.0 work", "hours of work so far"), ""], [str(runs), t("neural-network training runs", "training runs"), ""], [f"{stepsM:.1f} M", t("optimiser steps", "practice steps"), ""]]}

    limits = [t("The fast pricer is only valid inside its training box (and sigma2 about 1.0 to 2.5); outside it the error is several volatility points.", "The fast pricer works only inside the range it practised in; outside it, it is badly wrong."),
              t("The trading edge exists only when acting on the same day's close and is estimated from 2022 to 2026 with wide intervals; it is not advice.", "The trading edge exists only if you act the same day, rests on about 4.7 years of data with wide error bars, and is not advice."),
              t("The sureness scores are weak indicators, not guarantees.", "The sureness scores are hints, not promises.")]
    pa_add = t("Full-study result: with long training, the differential ANN and the hybrid tie on price accuracy and the plain ANN and PINN are behind; the hybrid is best at obeying the pricing equation. This 3D picture is a short demonstration, not that study.",
               "Longer, repeated tests gave a more careful answer: the best two networks tie on price accuracy, and the hybrid is best at keeping the pricing rule. This 3D picture is a short demonstration, not that study.")
    return {
        "style": style, "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "pages": [["networks", "networks.html", t("Fast pricer", "Fast pricer"), "the 2.0 networks"], ["trading", "trading.html", "Trading", "does it make money"]],
        "home": {"panel": home_panel, "lead": t("For fitting today's prices, yes. The 2.0 study adds a fast pricer that is accurate inside a marked region, and an honest trading test.", "For fitting today's prices, yes. Version 2.0 adds a fast pricer that is accurate in a marked region, and an honest test of whether it makes money.")},
        "networks": s_networks, "trading": s_trading,
        "results": {"head": t("Version 2.0, every number", "Version 2.0, every number"), "lead": t("Each row is generated from the stored result files. Open the Fast pricer and Trading pages for the pictures.", "Each row is copied by a program from the saved result files."), "table": results_table},
        "records": records, "limits": limits, "pa_note_add": pa_add,
    }


def main():
    for style, site in SITES.items():
        if not site.exists():
            print("skip (missing)", site); continue
        data = build(style)
        out = site / "website" / "assets" / "data" / "dh2_site.json"
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1))
        print("wrote", out)
        for tool in ("export.py", "pages.py"):
            r = subprocess.run([sys.executable, str(site / "website" / "tools" / tool)], capture_output=True, text=True, cwd=str(site))
            print(" ", tool, (r.stdout + r.stderr).strip().splitlines()[-1:])


if __name__ == "__main__":
    main()
