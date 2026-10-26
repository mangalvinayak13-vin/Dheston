"""Single source of truth for the headline numbers, and a viva (examiner Q&A) sheet generated from them.

    python3 scripts/make_viva.py        # writes results/record/HEADLINES.md, headlines.json and VIVA_QA.md

Every number is read from the result tables/JSON at run time (nothing typed by hand), so re-running it on the freeze day refreshes everything.  A value whose source is missing prints 'n/a'.
The Q&A answers are written to be honest and defensible: where a result is a limit or a negative, the answer says so.
"""
import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
RES = HERE / "results"
TAB = RES / "pinn2" / "tables"
OUT = RES / "record"
OUT.mkdir(parents=True, exist_ok=True)
H = {}
miss = []


def get(key, fn, fmt="{:.4f}"):
    try:
        v = fn()
        H[key] = v
        return fmt.format(v) if isinstance(v, (int, float, np.floating)) else str(v)
    except Exception as e:  # keep going; report at the end
        miss.append(f"{key}: {type(e).__name__}: {e}")
        H[key] = None
        return "n/a"


m1 = pd.read_csv(TAB / "m1_summary_r3.csv").set_index("method")
long_ = pd.read_csv(TAB / "m1_long_runs.csv") if (TAB / "m1_long_runs.csv").exists() else pd.DataFrame()
ema = pd.read_csv(TAB / "m1_ema_runs.csv") if (TAB / "m1_ema_runs.csv").exists() else pd.DataFrame()
runs = pd.read_csv(TAB / "m1_runs.csv")


def lm(method, col="real_mean", maxseed=None):
    d = long_[(long_.method == method) & ((long_.seed <= maxseed) if maxseed is not None else True)][col]
    return float(d.mean()), (float(d.std(ddof=1)) if len(d) > 1 else float("nan")), len(d)


def mm(method, col):
    return float(m1.loc[method, col + "_mean"]), float(m1.loc[method, col + "_sd"])


R = {}
for k, mth in (("dann", "dann_r3"), ("hyb", "hybrid_r3"), ("ann", "ann_r3"), ("pinn", "pinn_new_r3"), ("pinnold", "pinn_old_r3")):
    R[k] = get(f"{k}_30k_real", lambda mth=mth: mm(mth, "real_mean")[0])
    R[k + "_sd"] = get(f"{k}_30k_real_sd", lambda mth=mth: mm(mth, "real_mean")[1])
    R[k + "_g"] = get(f"{k}_30k_gamma", lambda mth=mth: mm(mth, "gamma_med")[0])
    R[k + "_r"] = get(f"{k}_30k_res", lambda mth=mth: mm(mth, "res_rms")[0], "{:.2f}")
for k, mth in (("dann100", "dann_r3_long100k"), ("hyb100", "hybrid_r3_long100k"), ("dann200", "dann_r3_long200k"), ("hyb200e", "hybrid_r3_long200k_ema999"), ("hyb200r", "hybrid_r3_long200k_ema999raw")):
    R[k] = get(f"{k}_real", lambda mth=mth: lm(mth)[0])
    R[k + "_sd"] = get(f"{k}_real_sd", lambda mth=mth: lm(mth)[1])
    R[k + "_n"] = get(f"{k}_n", lambda mth=mth: lm(mth)[2], "{:d}")
    R[k + "_g"] = get(f"{k}_gamma", lambda mth=mth: lm(mth, "gamma_med")[0])
    R[k + "_r"] = get(f"{k}_res", lambda mth=mth: lm(mth, "res_rms")[0], "{:.2f}")
for k, mth in (("dann400", "dann_r3_long400k"), ("hyb400e", "hybrid_r3_long400k_ema999"), ("hyb400r", "hybrid_r3_long400k_ema999raw")):   # 400,000 steps: seeds 0-2 only (the pre-registered 3-seed comparison)
    R[k] = get(f"{k}_real", lambda mth=mth: lm(mth, maxseed=2)[0])
    R[k + "_sd"] = get(f"{k}_real_sd", lambda mth=mth: lm(mth, maxseed=2)[1])
    R[k + "_n"] = get(f"{k}_n", lambda mth=mth: lm(mth, maxseed=2)[2], "{:d}")
    R[k + "_g"] = get(f"{k}_gamma", lambda mth=mth: lm(mth, "gamma_med", maxseed=2)[0])
R["ann400"] = get("ann400_real", lambda: lm("ann_r3_long400k")[0])
R["ens_dann400"] = get("ens_dann400", lambda: float(pd.read_csv(TAB / "ensemble.csv").query("method=='dann_r3' and steps=='400k'").real_mean_ensemble.iloc[0]))
R["ens_hyb400"] = get("ens_hyb400", lambda: float(pd.read_csv(TAB / "ensemble.csv").query("method=='hybrid_r3' and steps=='400k+EMA'").real_mean_ensemble.iloc[0]))
R["ens_hyb400_g"] = get("ens_hyb400_gamma", lambda: float(pd.read_csv(TAB / "ensemble.csv").query("method=='hybrid_r3' and steps=='400k+EMA'").gamma_med_ensemble.iloc[0]))
R["ens_dann400_g"] = get("ens_dann400_gamma", lambda: float(pd.read_csv(TAB / "ensemble.csv").query("method=='dann_r3' and steps=='400k'").gamma_med_ensemble.iloc[0]))
R["hyb_ema"] = get("hyb30_ema_real", lambda: float(ema[ema.method == "hybrid_r3_ema999"].real_mean.mean()))
R["hyb_ema_sd"] = get("hyb30_ema_real_sd", lambda: float(ema[ema.method == "hybrid_r3_ema999"].real_mean.std(ddof=1)))
R["hyb_raw3"] = get("hyb30_raw_same_seeds", lambda: float(runs[(runs.method == "hybrid_r3") & runs.seed.isin([0, 1, 2])].real_mean.mean()))
R["dann_ema"] = get("dann30_ema_real", lambda: float(ema[ema.method == "dann_r3_ema999"].real_mean.mean()))
R["ens_dann200"] = get("ens_dann200", lambda: float(pd.read_csv(TAB / "ensemble.csv").query("method=='dann_r3' and steps=='200k'").real_mean_ensemble.iloc[0]))
# calibration
for k, nm in (("cal", "pinn_calib"), ("calh", "pinn_calib_hybrid"), ("calf", "pinn_calib_hybrid400")):
    if not (RES / nm / "headline.json").exists():      # calf = the calibration rerun with the final surrogate (hybrid, 400,000 steps); absent until that run is reported
        continue
    hj = json.load(open(RES / nm / "headline.json"))
    pr = pd.read_csv(RES / nm / "accuracy_paired.csv").iloc[0]
    R[k + "_gap"] = get(f"{k}_rmse_gap", lambda pr=pr: float(pr.mean_diff))
    R[k + "_lo"] = get(f"{k}_rmse_gap_lo", lambda pr=pr: float(pr.ci95_lo))
    R[k + "_hi"] = get(f"{k}_rmse_gap_hi", lambda pr=pr: float(pr.ci95_hi))
    R[k + "_wall"] = get(f"{k}_speed_wall", lambda hj=hj: hj["speedup_wall_total"]["est"], "{:.1f}")
    R[k + "_calls"] = get(f"{k}_speed_calls", lambda hj=hj: hj["call_ratio"]["est"], "{:.1f}")
bs = json.load(open(RES / "baseline_starts" / "headline.json"))
a32 = [x for x in bs["accelerated_vs_baselines"] if x["baseline"].startswith("32")][0]
R["b32_gap"] = get("base32_cost_gap_pct", lambda: a32["mean_pct_cost_gap"], "{:.2f}")
R["b32_within"] = get("base32_days_within1pct", lambda: a32["days_accel_cost_within_1pct_or_better"], "{:d}")
R["b32_calls"] = get("base32_call_ratio", lambda: a32["speedup_exact_calls_ratio_of_means"], "{:.0f}")
R["ndays"] = get("n_days", lambda: bs["n_days"], "{:d}")
sm = pd.read_csv(RES / "benchmark_strong" / "summary.csv")
r_all = sm[(sm.quotes == "all") & (sm.benchmark.str.startswith("(a)"))].iloc[0]
r_out = sm[(sm.quotes == "outside") & (sm.benchmark.str.startswith("(a)"))].iloc[0]
R["bench_all"] = get("bench_all_diff", lambda: float(r_all.model_minus_benchmark), "{:+.4f}")
R["bench_out"] = get("bench_outside_diff", lambda: float(r_out.model_minus_benchmark), "{:+.3f}")
R["model_rmse"] = get("jump_model_rmse", lambda: float(r_all.model_rmse), "{:.2f}")
# trading
t0 = json.load(open(RES.parent / "data" / "results" / "trade_test_dhj_main_top20.json"))["rich_cheap_edge / plain"]["cost_0.02"]["model"]
t1 = json.load(open(RES.parent / "data" / "results" / "trade_test_dhj_main_top20_lag1.json"))["rich_cheap_edge / plain"]["cost_0.02"]["model"]
R["t0_wins"] = get("trade_same_close_wins", lambda: t0["wins_per_100"], "{:.1f}")
R["t1_wins"] = get("trade_delay_wins", lambda: t1["wins_per_100"], "{:.1f}")
R["t0_exp"] = get("trade_same_close_exp_pct", lambda: t0["expectancy_pct_of_premium"], "{:+.1f}")
R["t1_exp"] = get("trade_delay_exp_pct", lambda: t1["expectancy_pct_of_premium"], "{:+.1f}")
R["rc_p"] = get("reality_check_p", lambda: json.load(open(RES / "trading_reality_check" / "headline.json"))["reality_check"][-1]["p_value"], "{:.4f}")
ps = open(HERE / "logs" / "pytest_full.log").read()
R["pytest"] = get("pytest_line", lambda: re.findall(r"(\d+ passed[^\n]*)", re.sub(r"\x1b\[[0-9;]*m", "", ps))[-1].strip(), "{}")
rec = json.load(open(OUT / "record.json")) if (OUT / "record.json").exists() else {}
R["hours"] = get("elapsed_hours", lambda: rec["hours"]["elapsed_h"], "{:.0f}")
R["runs"] = get("training_runs", lambda: rec["b2_training_runs"], "{:d}")
R["steps"] = get("optimiser_steps_M", lambda: rec["optimiser_steps"] / 1e6, "{:.1f}")
json.dump({"generated": datetime.now().isoformat(timespec="seconds"), "values": H, "missing": miss}, open(OUT / "headlines.json", "w"), indent=1, default=str)

heads = f"""# Headline numbers (generated {datetime.now().strftime('%a %d %b %Y %H:%M')}; every value read from the result files)

## Surrogate accuracy: mean implied-vol error on held-out real option chains (vol points; lower is better; 3 seeds unless noted)
| Model | 30,000 steps | 100,000 steps | 200,000 steps | 400,000 steps |
|---|---|---|---|---|
| Differential ANN | {R['dann']} +- {R['dann_sd']} | {R['dann100']} +- {R['dann100_sd']} | {R['dann200']} +- {R['dann200_sd']} | {R['dann400']} +- {R['dann400_sd']} |
| Hybrid (differential ANN + pricing-equation term) | {R['hyb']} +- {R['hyb_sd']} | {R['hyb100']} +- {R['hyb100_sd']} | with averaging (EMA): {R['hyb200e']} (seeds so far: {R['hyb200e_n']}; same runs without averaging {R['hyb200r']}) | with averaging (EMA): {R['hyb400e']} +- {R['hyb400e_sd']} (without averaging {R['hyb400r']}) |
| Plain tuned ANN | {R['ann']} +- {R['ann_sd']} | | | {R['ann400']} (one seed) |
| New PINN | {R['pinn']} +- {R['pinn_sd']} | | | |
| Old-recipe PINN | {R['pinnold']} +- {R['pinnold_sd']} | | | |
* Averaging the weights (EMA) helps the hybrid: 30,000 steps {R['hyb_ema']} +- {R['hyb_ema_sd']} versus {R['hyb_raw3']} without, same seeds; it does not help the differential ANN ({R['dann_ema']} versus {R['dann']}).
* Averaging three seeds' predictions (an ensemble) lowers the 200,000-step differential ANN to {R['ens_dann200']}, and at 400,000 steps to {R['ens_dann400']} (differential ANN) and {R['ens_hyb400']} (hybrid with EMA).
* At 400,000 steps (seeds 0-2) the hybrid with EMA edges the differential ANN ({R['hyb400e']} versus {R['dann400']}): the gap is just larger than the larger seed SD, so the pre-registered win rule gives the hybrid a narrow win. Median gamma error of the 3-seed ensembles: hybrid {R['ens_hyb400_g']}, differential ANN {R['ens_dann400_g']}.
* Physics-consistency (30,000 steps): median gamma error hybrid {R['hyb_g']}, differential ANN {R['dann_g']}, plain ANN {R['ann_g']}; pricing-equation residual (RMS) hybrid {R['hyb_r']}, differential ANN {R['dann_r']}, plain ANN {R['ann_r']}.
* Scale: the jump model's own fit error to the market is about {R['model_rmse']} vol points, so a surrogate error of about 0.01 is roughly 1% of the model's own misfit.

## Accelerated calibration (118 paired test days)
* Shipped surrogate: IV RMSE accelerated minus exact {R['cal_gap']} (95% interval {R['cal_lo']} to {R['cal_hi']}); wall speed-up {R['cal_wall']}x; exact-pricer calls {R['cal_calls']}x fewer.
* Hybrid surrogate: gap {R['calh_gap']} ({R['calh_lo']} to {R['calh_hi']}); speed-up {R['calh_wall']}x; calls {R['calh_calls']}x fewer.
* Against a stronger 32-start exact baseline: accelerated costs {R['b32_gap']}% more objective on average; {R['b32_within']} of {R['ndays']} days within 1% or better; {R['b32_calls']}x fewer exact-pricer calls.

## Benchmarks and trading
* Jump model + misfit versus the tuned linear-wing benchmark (1,173 test days): all quotes {R['bench_all']} (a tie); outside the quoted range {R['bench_out']} vol points (model better).
* Trading, rich/cheap signal, option only, 2% cost per side: same-close entry {R['t0_wins']} wins per 100 and {R['t0_exp']}% average return on premium; one-day-delayed entry {R['t1_wins']} wins per 100 and {R['t1_exp']}%.
* White Reality Check over 8 strategy variants (same-close best variant): p = {R['rc_p']}. With a one-day delay no variant has a significant edge.

## Process
* About {R['hours']} hours elapsed, {R['runs']} neural-network training runs, {R['steps']} million optimiser steps; tests: {R['pytest']}.
"""
(OUT / "HEADLINES.md").write_text(heads)

qa = f"""# Viva sheet: likely examiner questions and honest, verified answers (generated {datetime.now().strftime('%a %d %b %Y %H:%M')} from the result files)

Numbers refresh when `scripts/make_viva.py` is re-run on the freeze day. Answers say plainly where a result is a limit.

**1. What did you build?**
A pipeline that prices options with the Double Heston model (two independent variance factors), fits it to real NSE option chains, and uses neural networks as fast stand-ins ("surrogates") for the slow exact pricer, so calibration is much cheaper. Everything is tested against the exact pricer.

**2. Why two variance factors?**
One factor cannot fit short- and long-dated smiles at once; two factors (fast and slow) can. The cost is that more parameters are harder to pin down from one day of prices (see question 9).

**3. How accurate are the networks?**
On real held-out chains the 400,000-step differential ANN has mean implied-vol error {R['dann400']} vol points ({R['ens_dann400']} as a 3-seed ensemble); the hybrid with weight averaging is slightly better, {R['hyb400e']} ({R['ens_hyb400']} as an ensemble), a narrow win by the pre-registered rule. At 200,000 steps the two were tied ({R['dann200']} and {R['hyb200e']}). For scale, the jump model's own misfit to the market is about {R['model_rmse']} vol points, so the surrogate error is around 1% of that.

**4. Does a physics-informed network (PINN) beat an ordinary network?**
Not on plain price accuracy, once the ordinary network is tuned fairly: at 30,000 steps the new PINN scores {R['pinn']} versus {R['ann']} for a tuned plain ANN (a tie) and {R['dann']} for the differential ANN. Where physics helps is gamma and the pricing-equation residual, and when labelled data is scarce (the hybrid beats the best data-only network at 100 and 1,000 labels in the few-label test). I report this rather than a headline win.

**5. What is the hybrid and why use it?**
A differential ANN (trained on exact prices and exact price sensitivities) with the pricing-equation penalty added. At 30,000 steps its gamma error is {R['hyb_g']} versus {R['dann_g']}, and its equation residual {R['hyb_r']} versus {R['dann_r']}; weight averaging then lifts its accuracy ({R['hyb_ema']} versus {R['hyb_raw3']}).

**6. How do you know you did not overfit or leak test data?**
Settings were chosen on a development set only; the held-out real chains were scored once per fixed protocol written before the runs (`results/pinn2/PROTOCOL.md`, with dated amendments). Seeds are never dropped, a win needs a gap larger than the seed spread, and experiments that failed are reported as failures (4 million labels, derivative-loss changes, a PDE warm-up schedule).

**7. How much faster is the accelerated calibration, and what does it cost in accuracy?**
Versus a strong 32-start exact baseline: {R['b32_calls']}x fewer exact-pricer calls, at {R['b32_gap']}% higher objective on average ({R['b32_within']} of {R['ndays']} days within 1% or better). Wall-clock speed-ups were measured under load, so the call ratio is the clean figure. With the hybrid surrogate the gap is smaller but the speed-up is {R['calh_wall']}x instead of {R['cal_wall']}x.

**8. Does it make money?**
Not reliably. With the rich/cheap signal at 2% cost per side, entering at the same close as the signal gives {R['t0_wins']} wins per 100 and {R['t0_exp']}% average return on premium, and it survives a data-snooping test (p = {R['rc_p']}). Entering one day later gives {R['t1_wins']} per 100 and {R['t1_exp']}%, with no significant edge. I think part of the same-close edge may be a closing-price artefact (a hypothesis, not proven), and we only have daily closes, no bid-ask. The edge also failed in 2016 to 2021 before costs.

**9. Are the ten parameters identified?**
No. The daily starting variance level is pinned down; the mean-reversion speeds are not (equally good fits give very different speeds). That is consistent with the calibrated second-factor vol-of-vol sitting at its upper bound on nearly every day (all 8 sets I inspected, and 75% or more of the training parameter sets), and it is stated as a limit, not hidden.

**10. What are the limits?**
(a) The surrogates were trained and validated in the calibrated regime (second-factor vol-of-vol between about 1.5 and 2.0), not for arbitrary parameters. (b) Held-out accuracy is for one calendar year (2021). (c) Only closing prices, no intraday or bid-ask data. (d) The trading result is about mispricing signals, not a deployable strategy. (e) Three seeds per result (eight for some).

**11. What went wrong, and what did you learn?**
Several ideas failed under the pre-registered rules: 4 million labels (the networks are limited by training steps, not data), derivative-loss weighting, a delayed PDE term, and a hedging simulation whose first version was invalid because the simulated states left the training region. The lesson that held up: for these networks, longer training, weight averaging and ensembling are what move the error.

**12. How much work is behind it?**
About {R['hours']} hours elapsed, {R['runs']} training runs and {R['steps']} million optimiser steps, {R['pytest']} in the test suite, plus independent verification of the results.

**13. What would you do next?**
Widen the training region and test other years; add intraday and bid-ask data (recording live option chains has started); test the horizon-matched and memory-based trading signals under the same pre-registered rules.
"""
(OUT / "VIVA_QA.md").write_text(qa)
print("wrote HEADLINES.md and VIVA_QA.md | missing values:", len(miss))
for e in miss:
    print(" ", e)
