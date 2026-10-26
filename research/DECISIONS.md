# DECISIONS

Format: context, options, choice, why. Status: **Proposed** needs your approval; **Decided** was your answer.

## Status update 26 Oct (your answers)
D2 approved. D3, D4, D5 approved "as recommended". D6 (N = 50 floor) approved with the recommendations. D9, D10 approved. Roles do not matter. Reviewer subagent allowed at Gates A and D, small prompt. No video and no rehearsals (overrides the charter). Push approved (branch only, not `main`).

## D13 (Proposed, you asked 26 Oct "train on 2000 to 2017 too?"): add 2008 to Sep 2016 as a locked backward holdout, not as training data
Context: the NSE old-format archive has NIFTY option files back to 2002 (tested 26 Oct). Liquidity (NIFTY option contracts that traded on a sample day): 2002 15, 2005 55, Oct 2008 219, May 2010 133, Aug 2012 174, Sep 2014 234; compare 2016 when only about 10% of contract-days traded. So 2002 to 2007 is too thin to fit a surface; 2008 onward is comparable to our early years.
Options: (a) ignore; (b) train/tune on it; (c) keep it untouched and use it once as extra out-of-time evidence. Choice: **(c)**. The repo's data start in Oct 2016 and no prior analysis touched earlier dates [Verified: earliest raw file 2016-10-03; `fetch_nse_old` default start 2016-10-03], so 2008-01-02 to 2016-09-30 is genuinely unseen. It is the cleanest test we can get of the frozen v0 rules, because the 2022 to 2026 test period is contaminated. It also adds eras (2008 crisis, 2011, 2013 taper tantrum, 2014 to 2016) for regime robustness. There is no "training" in the Heston calibration (daily fit); for a later ML model, extra history helps only if the era structure is respected (CPCV across eras).
Caveats: no weekly options before 2019; STT was 0.017% on option sales until 31 May 2016 (NSE/FATAX/32385) and exchange charges before 2016 are unverified; lot sizes differ; thinner books mean more stale prices (the engine already refuses zero-volume fills). Compute: about 2,200 days to download (polite rate, about 25 min, well under 2 GB) and about 1 h to walk-forward at 6 workers.
Safeguards: separate folder `data/nse_index_pre2016` with its own manifest (the main store's hash stays `705b3b9a…426a`); a second locked period in `src/dhq/holdout.py`; unlock once with your approval; the plan to use it is written before any result is seen. This supplements D5 (it does not replace the 2026 weak holdout).

## D11 (Decided by me within your "do as recommended", 26 Oct): constant lot size in the backtest
Context: NIFTY lot size changed several times (75 to 65 in Oct 2025, 25 to 75 in Oct 2024, earlier steps not confirmed from primary sources). Options: reconstruct a dated lot table from NSE circulars (slow, error-prone) vs a constant lot. Choice: **constant 65-unit lot for all history**; sizing in whole lots of 65 units; per-unit returns are unaffected; the real lot (65 now) is used in the live pipeline. Why: lot size only scales position size and fixed charges, not per-unit return; a wrong dated table would add risk without improving the result. Revisit if brokerage per order turns out to dominate small positions.

## D12 (Decided by me, 26 Oct): do not fill on zero-volume contract-days
Context: only 29% of contract-days traded (DATA_QUALITY.md). Choice: the engine refuses fills when the entry or exit day had zero volume (tested). Why: those closes are stale settlement-style prices.

## D1 (Decided, 26 Oct): which strategy first
Context: the brief assumes a cross-section of equities; the repo prices and forecasts NIFTY option surfaces. Options: option rich/cheap; index/futures direction or volatility; NIFTY 50 stocks. Choice (your answer): **option rich/cheap first; the other two only if time allows, in shadow mode.** Why: it is the repo's own model; the others are stretch.

## D2 (Decided / Proposed): data path
Context: free data only; ten years of NIFTY options; no survivorship in an index chain, but there are expired and never-traded contracts.
Options: (a) NSE bhavcopy archives (old format to Jun 2024, UDiFF after); (b) Upstox expired-contract candles; (c) yfinance; (d) Kaggle CSVs.
**Proposed primary: (a).** Tested today [Ran]: `dh2.fetch_nse` fetched 79 files for Jan to Apr 2025 plus 5 for 19 to 23 Oct 2026 (newest file Fri 23 Oct); `dh2.fetch_nse_old` fetched Oct 2016 days in the same schema. Files are small (170 to 320 kB/day, so the full 10 years is about 0.5 GB as the README says). No quotes (only OHLC, settle, OI, volume). Terms: NSE archive files are public; keep to the repo's backoff and workers 2 to 6, cache everything; record download dates (to do in week 2).
**Fallback: (b)** Upstox free API for recent minute data and live checks (verify what expired-contract history is free before relying on it). (c) has the index only, (d) is unverifiable unless the source is recorded.
Gaps to verify: lot-size history by date, NSE trading holiday and special-session calendar, risk-free series.

## D3 (Proposed): "factor composite" and baselines for options
Equity factors (momentum, reversal) do not exist for a chain. Proposed model-free composite on the same chain and execution: (i) rich/cheap vs the time-scaled smile (no model), (ii) vs a tuned linear-wing smile, (iii) term-structure slope, (iv) distance to the previous day's IV for the same contract (mean reversion). Naive baselines: zero (no trade), always-sell-premium at the same size (your own note that selling wins 61 to 65 of 100), random contracts with the same mix. v0 = the existing rich/cheap and forecast signals.

## D4 (Proposed): execution and labels
Decide after close on day t; enter at day t+1's close; exit at day t+2's close (horizon 1) or later (horizons 2 to 5). Reason: no quotes in bhavcopy, and the repo already found same-close entry to be a closing-print artefact. Open-price entry later if the open price is reliable. Shorts need margin: model SPAN-like margin as a configurable percent of notional (verify NSE margin rules) and report return on margin, not on premium.

## D5 (Proposed): holdout
**1 Apr 2026 to the freeze date** (about 8.5 months, roughly 175 trading days), weakly contaminated, locked in code with `research/HOLDOUT_ACCESS.log`. Everything before 1 Apr 2026 is development (CPCV/walk-forward). Final evidence: live record from 14 Dec.

## D6 (Proposed): trial count
Start DSR at N = 50 as a conservative floor (8 Reality Check + 4 round 2 + 15 forecast settings + about 8 benchmark variants + sureness/tail/reserve/cost/stress looks + unlogged earlier thresholds). Rebuild the exact log in week 1 from `results/*/PREREG*.md` and update.

## D7 update (26 Oct, later): cost rates read from primary sources
Verified in `configs/dhq/costs.yaml` (circulars downloaded and read): **STT on option sales** 0.05% from 1 Jun 2016 (NSE/FATAX/32385), 0.0625% from 1 Apr 2023 (56235), 0.10% from 1 Oct 2024 (63809), 0.15% from 1 Apr 2026 (73524); **NSE charge + IPFT** Rs 3,553 per crore of premium each side from 1 Mar 2026 (NSE/FA/73061). Read on NSE's investor page: **SEBI turnover fee** 0.0001% (Rs 10 per crore), **stamp duty** 0.003% on the buyer for equity options. Correction: my earlier "Rs 35.03 per lakh" figure left out the Rs 50 per crore IPFT contribution (0.03503% vs 0.03553%).
Still unverified: brokerage (an assumption of Rs 20 per order), GST (18%, official notification not read), the exchange charge before 1 Mar 2026 (volume slabs until 27 Sep 2024; circular NSE/FA/64323 not read), stamp duty before 1 Jul 2020. The engine warns whenever an unverified rate is in force.

## D7 (Proposed): cost model sources (checked 26 Oct on the web; verify on official pages before coding)
- STT on option sale: 0.15% of premium from 1 Apr 2026 (was 0.1%); sources: Budget 2026 coverage (finnovate.in, icicidirect.com, 5paisa.com). Futures sell: 0.05% (was 0.02%).
- Exchange transaction charges: NSE revised on 27 Feb 2026 (circular NSE/FA/73061); the old figure I saw was Rs 35.03 per lakh of premium (2024), so **not current: read the circular**.
- SEBI turnover fee, stamp duty (buy side), GST on brokerage/charges, broker fee: not yet looked up: verify.
- NIFTY weekly expiry is Tuesday since Sep 2025 (one weekly per exchange); lot size listed as 75 in one source: verify against NSE.
Config will hold each rate with effective dates so history uses the then-current rate.

## D8 (Proposed): risk-free rate
RBI/FBIL 91-day T-bill yield (secondary market), daily or weekly. Source and terms to verify in week 1. Fallback: the implied financing rate the repo already extracts, as a sensitivity only.

## D9 (Proposed): package layout
New package `src/dhq/` (working name; see BLUEPRINT.md), importing `dh2` and `pricer`; legacy code stays put. CLI `python -m dhq <command>`.

## D10 (Proposed): working title and thesis
**"Sealed Smile"**: *A jump-diffusion model of the NIFTY option surface, tested the way a quant committee would test it: real costs, a one-day execution delay, a locked holdout and a hash-sealed live ledger, so every claim shows how much of a naive edge actually survives.*
