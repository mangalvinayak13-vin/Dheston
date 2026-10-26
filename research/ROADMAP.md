# ROADMAP: 26 Oct 2026 to the exhibition on Sun 1 Feb 2027

Source: Appendix A of the brief (replaces charter section 9). Gates, thresholds and rules below are unchanged from the appendix; nothing is loosened. Phase 0 changes are marked **[P0]** and need approval. Status key: ✅ done, ⚠️ partial, ❌ missed (filled in each Friday with evidence).

## [P0] Changes made in Phase 0
1. **Exhibition is Sun 1 Feb 2027** (your answer). The 13 weeks run to Sun 24 Jan as written; **week 14 (25 Jan to 1 Feb)** is final rehearsal and exhibition week. No gate moves.
2. **Strategy first = NIFTY option rich/cheap signals from the Double Heston surface forecast** (your answer). The brief's equity wording is translated: "universe" = the tradable NIFTY option chain on each date; "cross-section" = the contracts of one day; "rank IC" = rank correlation of the signal with the next-executable-price return across that day's contracts; "factor composite" = a model-free options composite (see DECISIONS D3). Strategies 2 (NIFTY index/futures) and 3 (NIFTY 50 stocks) are stretch only, and start only after Gate B passes with time to spare, always in shadow mode, never live without approval.
3. **Execution convention (proposed): decide after the close on day t, enter at day t+1's close**, exit at day t+2's close (the existing one-day-delay test). Reason: NSE bhavcopy has open/high/low/close but no quotes, and the repo's own result is that same-close entry is a closing-print artefact. Open-price entry is a later option. Needs approval (D4).
4. **Holdout (proposed): 1 Apr 2026 to the freeze date**, flagged weakly contaminated (D5). The live record from 14 Dec is the only clean out-of-sample evidence and is presented as such.
5. **Trial count carried over: at least 8 variants (Reality Check) + 4 (round 2) + 4 (sureness quartile reads) + 15 forecast settings + unlogged earlier thresholds.** Start the DSR count at 50 as a conservative floor until the log is reconstructed in week 1 (D6).
6. Data and cost facts checked on the web today are in DECISIONS (D2, D7). Items not verified are marked "verify".

## Decisions applied (26 Oct, your answers)
D2 NSE bhavcopy primary, D3 to D5 as recommended, D9 `src/dhq/`, D10 title "Sealed Smile" approved. Roles and names do not matter: tasks keep their role tags but nobody needs to be assigned. A reviewer subagent is allowed at Gate A and Gate D only, with a small prompt (token cost kept low). **No backup video and no rehearsals:** the Gate E video, the week 13 and 14 rehearsals and the dress rehearsal are removed; the booth runbook, user testing, viva bank and learning docs stay (charter 7.10), because they are not rehearsals or video. Branch `charter-phase0` is pushed (not merged).

## Operating rules (verbatim from the appendix)
- Two tracks run in parallel from week 2: Research & Validation, and Data & Platform. They merge at go-live.
- Roles (merge if the team is smaller; we are 4, so each person holds one role): DATA (data foundation), RES (features, models, research), VAL (backtest, costs, statistics, portfolio and risk; never validates work they built), OPS (live pipeline, monitoring, exhibit). Every task carries a role tag. **[P0] Proposed owners: names are not known to me; assign A=DATA, B=RES, C=VAL, D=OPS in week 1.**
- Weekly rhythm: Monday plan and pre-register hypotheses and thresholds in `RESEARCH_LOG.md` before running anything; Friday run the charter section 10 review, check the week's "done when" items, update this file; Saturday explain-back session on the week's topic (charter 7.10).
- Definition of done: merged through a pull request; tests green in CI; review clean (no open P0 or P1); explainer updated; any reported number written to the numbers registry.
- Status at the end of each week: every item ✅ ⚠️ ❌ with evidence (run IDs, commits, test names).
- Work-in-progress limit: at most two open milestones per track.
- Severity: P0 invalidates results (leakage, wrong timing, cost or accounting bug) and blocks merges and gates; P1 is material and is fixed within the week; P2 goes to the backlog.
- A week isn't done until its "done when" items pass; unfinished work carries over; scope is cut in the order below, never quality.
- Slip rules: Gate A may slip at most one week (time comes out of research scope). Go-live may slip at most one week (Mon 21 Dec at the latest). The exhibit and rehearsal weeks never shrink.
- Deliberate changes from charter section 9: the holdout is evaluated before go-live; go-live is Mon 14 Dec. About 29 trading days of live record will exist by 24 Jan (about 34 by 1 Feb). That proves the system runs honestly; it cannot prove an edge: for a Sharpe around 1.5 the minimum track record length is roughly 300 trading days. We say so openly.

Cut list (first to last): 1 Streamlit deep-dive app; 2 v2 shadow research (and strategies 2 and 3); 3 Hansen SPA test (keep the paired bootstrap); 4 interactive explorer for exhibit piece 4 (keep static charts); 5 optimiser (keep rank weights with volatility targeting); 6 LambdaRank and multi-model ensembles (keep seed averaging); 7 paper length (keep the core sections).
Never cut: leakage, time-travel and known-answer tests; the point-in-time universe or an explicit, measured survivorship estimate; the full cost model; the holdout lock and pre-registration; live-backtest parity; the hash-chained ledger; the bias waterfall; the model card; the numbers audit.

## Pre-registered thresholds (verbatim; to be committed with a hash before Gate A)
All are out of sample in the pre-holdout period, net of 1x costs, Sharpe on returns in excess of the risk-free rate.
Gate B: the ML candidate becomes v1 only if it passes all of:
1. Mean daily rank IC > 0 with t-stat >= 3 (Newey-West or block bootstrap, accounting for overlapping labels).
2. Net Sharpe: the lower bound of the 90% block-bootstrap confidence interval is above 0.
3. Deflated Sharpe ratio >= 0.95, using the full trial count.
4. Probability of backtest overfitting < 0.3.
5. Beats the factor composite on net Sharpe (paired block bootstrap, one-sided p < 0.10).
6. Robustness: positive net Sharpe in at least 70% of calendar years and in both high- and low-volatility regimes; still positive at 2x costs and with a one-day execution delay.
Otherwise the factor composite becomes v1. If the composite also fails criteria 1 to 4, it still goes live as an honest baseline strategy, and we claim no edge.
Holdout rule (week 7): commit the analysis plan (metrics, comparisons, this rule) with its hash before unlocking; one unlock evaluates the Gate B choice, the factor composite and the naive baselines, each walking forward through the holdout with its frozen procedure; keep the Gate B choice if its holdout net Sharpe is above 0 and above the 5th percentile of its CPCV out-of-sample distribution, otherwise switch v1 to the factor composite; report every result.
Kill switch (defaults; finalise at Gate C): go flat if live drawdown exceeds the backtest's 99th-percentile drawdown for the same horizon; or rolling 60-day rank IC falls below its backtest 1st percentile; or data validation fails three trading days in a row.
**[P0] Honest warning:** your repo's own results show no trade edge after a one-day delay (net Sharpe-like ratios of -0.67 to +0.33 in `results/trading_reality_check/README.md`). Gate B criterion 6 (positive with a one-day delay) will probably fail on the current signal. The plan below treats "the factor composite goes live and we claim no edge" as the most likely outcome and makes that a good exhibit, not a failure.

## Summary
| Week | Dates | Focus | Gate |
|---|---|---|---|
| 1 | 26 Oct to 1 Nov | Phase 0: inventory, blueprint, pre-registration | Blueprint approved |
| 2 | 2 to 8 Nov | Data foundation I; backtest and cost engine | Data-path decision (Wed 4 Nov) |
| 3 | 9 to 15 Nov | Point-in-time universe; features and labels with leakage tests | |
| 4 | 16 to 22 Nov | Validation suite; honest rebaseline; bias-waterfall runs | Gate A (Sun 22 Nov) |
| 5 | 23 to 29 Nov | Research sprint 1; live pipeline build | |
| 6 | 30 Nov to 6 Dec | Research sprint 2; portfolio and risk; ledger | Gate B (Sun 6 Dec) |
| 7 | 7 to 13 Dec | Staging dry run; one-time holdout; freeze v1 | Gate C go-live ready (Sun 13 Dec) |
| 8 | 14 to 20 Dec | Go live (Mon 14 Dec); robustness; attribution | |
| 9 | 21 to 27 Dec | Capacity; stress tests; explainability; learning docs | |
| 10 | 28 Dec to 3 Jan | Research paper draft; model card | Gate D evidence lock (Sun 3 Jan) |
| 11 | 4 to 10 Jan | Exhibit I: live and sealed; bias waterfall | |
| 12 | 11 to 17 Jan | Exhibit II; user testing; paper final | Gate E exhibit ready (Sun 17 Jan) |
| 13 | 18 to 24 Jan | Freeze; rehearsals; backup video; booth runbook | Final freeze |
| 14 [P0] | 25 Jan to 1 Feb | Final rehearsals; offline dress rehearsal; regenerate numbers; exhibition Sun 1 Feb | `exhibition-final` tag (Thu 28 Jan) |

## Week 1 (26 Oct to 1 Nov): Phase 0
Tasks (all four): charter section 6 in full (inventory, provisional v0, contamination check, data feasibility, blueprint, risk register, decisions log) = **this session's files**. Still to do after approval:
- [VAL] Pre-register before any new modelling: benchmark; execution convention; risk-free source (RBI/FBIL 91-day T-bill; verify source and terms); cost components; holdout dates (committed with hash); the thresholds above; the Gate B selection rule; the trial count. Reconstruct the trial log from `results/*/PREREG*.md`.
- [OPS] Package skeleton, pinned environment, CLI skeleton, CI on every push (workflow exists from PR #3), holdout lock with its access log.
- Done when: blueprint approved; holdout dates and thresholds committed before any new model run; CI green; the old v0 reproduces from one command (`python -m dh2.demo` plus the cached tables today; full rebuild needs the 0.5 GB raw store, which week 2 re-creates).
- Learn: look-ahead, survivorship and overfitting biases; why a holdout must stay untouched.

## Week 2 (2 to 8 Nov): data foundation I; backtest and cost engine
- [DATA] Ingest NSE bhavcopy (old format 2016 to Jun 2024, UDiFF after) into an immutable hashed store; today's feasibility test downloaded both formats and the newest file is 23 Oct. Security master = contract ID (symbol, expiry, strike, type) plus lot-size history; calendar including Muhurat sessions; expiry-regime table (weekly Thursday until Aug 2025, Tuesday from Sep 2025; verify exact dates against NSE circulars). Index futures/spot for forwards and dividends handled by put-call parity as today. Decision Wed 4 Nov: if the primary path (NSE files) cannot give clean data for a 3-year sample, use the fallback (Upstox expired-contract candles within free limits, verify).
- [VAL] Backtest engine with explicit timing, test-first; full cost model with configurable rates (STT 0.15% on option premium on the sell side since 1 Apr 2026, 0.1% before; exchange charges per NSE circular NSE/FA/73061, verify rate; SEBI fee, stamp duty on buys, GST on charges, brokerage; all to verify from official pages), spread estimate (high-low or option-price-tier), square-root impact vs open interest and volume.
- [VAL] Known-answer tests: hold-the-benchmark, zero signal, a hand-calculated three-trade example exact to the paisa.
- Done when: two clean rebuilds of the raw store give identical hashes; five corporate-action analogues verified by hand (for options: five lot-size/expiry-regime changes and the Sep 2025 expiry-day switch); known-answer tests pass.
- Learn: how a trade's cost is built up; lot sizes and expiries.

## Week 3 (9 to 15 Nov): point-in-time universe; features and labels
- [DATA] Point-in-time tradable-chain builder: contracts quoted that day, minimum price, minimum volume/open interest, time to expiry bands; data quality report; reconcile forwards and the implied rate against India VIX and an independent source for at least 20 days; every exception explained.
- [RES] Feature/label framework with declared lookbacks: surface-fit state, misfit, jump intensity, moneyness, T, own-history features; labels = return from next-day close entry to the following close over the horizon, overlap tracked.
- [VAL] Tests: time-travel for every feature, leak canary, label alignment, no forward-fill across future dates; random-signal test with at least 200 seeds.
- Done when: the chain rebuilds deterministically for any date; reconciliation is within the tolerance set in week 1; every feature passes time-travel; the canary is caught; random signals show no edge before costs and lose after.
- Learn: point-in-time data; what leakage looks like in code.

## Week 4 (16 to 22 Nov): validation suite and honest rebaseline (Gate A)
- [VAL] Walk-forward with nested tuning; CPCV with purging and embargo; IC suite, strategy metrics, PSR, DSR, PBO, MinTRL, block-bootstrap CIs; tearsheet generator; regime/sensitivity hooks.
- [DATA] Freeze the research data snapshot (hash). All Gate A and B results use it.
- [RES] Rebaseline with a full tearsheet each: v0 (the existing rich/cheap and forecast signals), naive baselines, the options factor composite.
- [VAL] Bias-waterfall runs, each isolating one step: (1) v0 as originally claimed (same-close entry, 0% cost); (2) leakage/closing-print artefact fixed (one-day delay); (3) survivorship fixed (for options this is the explicit, measured survivorship estimate: expired/illiquid contracts, quotes that never traded); (4) realistic costs; (5) multiple-testing haircut.
- [OPS] Numbers registry `research/numbers.json` keyed by run ID.
- Gate A, Sun 22 Nov, all must hold: week 2 to 4 tests pass in CI; two clean end-to-end rebuilds give identical result hashes; the reviewer subagent and one teammate who didn't build the harness find no open P0; tearsheets exist for v0, the baselines and the composite; the waterfall runs are logged.
- Learn: backtest timing; Sharpe on excess returns; walk-forward vs CPCV; what DSR and PBO measure.

## Week 5 (23 to 29 Nov): research sprint 1; live pipeline build
- [RES] At most five pre-registered hypotheses, e.g. H1 rank target beats raw-return target; H2 residual (delta-hedged) labels give a more stable IC; H3 trees beat ridge; H4 a 2 to 5 day horizon beats 1-day on net Sharpe because turnover falls; H5 permutation-importance pruning keeps IC with fewer features. (Existing ideas H/M/N from `results/trading_reality_check/PREREG2.md` are already counted as trials and failed; do not repeat them.)
- [VAL] Independent check of every result before acceptance.
- [OPS, DATA] Live pipeline v0 with the composite as placeholder: daily ingest/validate, features, prediction, target portfolio, simulated fills with the backtest's own code.
- Done when: every hypothesis has a logged decision; the trial count is updated; the pipeline runs end to end on historical days and matches the backtester exactly.

## Week 6 (30 Nov to 6 Dec): research sprint 2; portfolio; ledger (Gate B)
- [RES] At most five more hypotheses. [VAL] Portfolio: baseline rank weights with volatility targeting; optimiser only if it beats it net of costs; risk model; first capacity estimate (option impact via open interest). [OPS] Hash-chained ledger and verifier; scheduled GitHub Actions job (IST = UTC+5:30; NSE posts the bhavcopy in the evening, leave a buffer); failure paths: missing data means no trade plus a GitHub issue, a late run is recorded as missed.
- Gate B, Sun 6 Dec: apply the pre-registered selection rule and thresholds; record the decision and evidence in DECISIONS.md.

## Week 7 (7 to 13 Dec): staging, holdout, freeze (Gate C)
- [OPS] Staging dry run Mon to Fri on a separate staging ledger, five consecutive trading days unattended.
- [VAL] Holdout: Mon commit the analysis plan with its hash; Tue one unlock, evaluated exactly as planned (**needs your approval**); Wed apply the rule, record the decision.
- [RES] Retrain v1 on all data to the freeze date with the frozen procedure. [VAL] Kill-switch thresholds from backtest distributions, committed. [OPS] Failure drills: missing data, late run, corrupted ledger entry (the verifier must catch it).
- Gate C, Sun 13 Dec, all must hold: staging ran five days unattended; staging P&L recomputed by the backtester matches to the paisa; drills pass; holdout decision recorded; v1 tagged `v1-frozen`; model card v0.9 exists. Then run the job manually once to write the first sealed entry for the Mon 14 Dec open.

## Week 8 (14 to 20 Dec): live; robustness and attribution
- Daily rota: evening check the run succeeded; morning check the entry exists and verifies before 09:15 IST; Friday live-backtest parity check.
- [VAL] Robustness on v1 (year, regime, costs 0 to 3x, one-day delay, parameters, universe size, rebalance frequency); attribution on market (NIFTY), India VIX and available factors; alpha with t-stat. [OPS] Monitoring v1.
- Done when: five live entries sealed and verified; robustness and attribution tearsheets final; monitoring updates daily.

## Week 9 (21 to 27 Dec): capacity, stress, explainability
- [VAL] Capacity curve and the capital at which net Sharpe halves; stress on historical crises in our data (e.g. Mar 2020, from the 2016 start) plus hypothetical shocks. [RES] SHAP explanations. [ALL] `docs/learn/` explainers and quizzes. [OPS] Verify holiday handling live: 25 Dec shows "market closed", not "missed" (also Republic Day 26 Jan).
- Done when: capacity and stress results are in the tearsheet; SHAP outputs feed the registry; all explainers exist.

## Week 10 (28 Dec to 3 Jan): paper and model card (Gate D)
- [ALL] Full paper draft, every figure generated by code with its run ID, MinTRL statement. [VAL] Model card v1.0; verify any scheduled refit against a backtest refit. Optional (first on the cut list): v2 shadow research, at most three hypotheses, own ledger.
- Gate D, Sun 3 Jan (evidence lock): every number in the paper comes from the registry; the reviewer subagent finds no unsupported claim; from now on only live numbers change.

## Week 11 (4 to 10 Jan): exhibit I
- [OPS] Static site regenerated by the daily job, plus offline copy; piece 1 live and sealed with a verify view; piece 2 bias waterfall from the logged runs. [VAL] Numbers audit script. Done when pieces 1 and 2 work online and offline and the audit passes.

## Week 12 (11 to 17 Jan): exhibit II and testing (Gate E)
- [OPS] Piece 3 why this contract (SHAP in plain language); piece 4 stress and cost explorer (precomputed). [ALL] User testing with three non-experts and one finance-literate person; fixes; poster and one-page handout content; final paper revision after a red-team pass; viva bank of 40+ questions.
- Gate E, Sun 17 Jan: exhibit runs from a clean laptop with no internet in under two minutes; numbers audit passes; user-test fixes merged. (Backup video removed by your decision.)

## Week 13 (18 to 24 Jan): freeze and rehearse
- Mon: code and content freeze; only P0 fixes after review; the live run continues. Written 30-second, 3-minute and 10-minute stories; a viva question drill (no rehearsals); offline check that the exhibit opens on the exhibition laptop; booth runbook (setup checklist, what to say, what to do if internet, laptop, live job or a data source fails).

## Week 14 [P0] (25 Jan to 1 Feb): final week and exhibition
- Mon 25 Jan: no model or exhibit changes. Tue 26 Jan is Republic Day (market closed; the ledger must say so). Thu 28 Jan: regenerate final numbers with the latest live data, run the final audit, tag `exhibition-final`. Fri 29 and Sat 30 Jan: offline copy synced and checked on the exhibition laptop; buffer for P0 fixes. Sun 1 Feb: exhibition day. (Check whether markets are open on Sunday 1 Feb: Union Budget day sessions have occurred on Saturdays/Sundays before; verify NSE's 2027 holiday and special-session calendar. If trading is on, the day's sealed entry is part of the show.)

## Exhibition day
Morning: confirm the day's sealed entry exists and verifies; keep the offline copy open as backup. During the day: show today's sealed predictions; after the close, show how they did.

## Status (updated each Friday; `tools/dhq_progress.py` reads these lines)
- Week 1: ⚠️ Phase 0 approved; pre-registration (hash logged), trial log N=53, `src/dhq/` skeleton + locked holdout, CI done. Open: names/roles not needed. Evidence: branch charter-phase0, tests 176 passed.
- Week 2: ⚠️ started early (26 Oct): hashed manifest (92 real files, identical hash on 3 runs: 11f74db4…0326), cost model + dated rates config, backtest engine, all test-first with hand-calculated cases; mutation check caught a timing bug in 5 tests. Later 26 Oct: full raw store downloaded (2,482 days, hash 705b3b9a…426a), data-quality report (DATA_QUALITY.md: only 10% of early contract-days traded, 59% by 2025), STT/SEBI/stamp/exchange rates verified from NSE circulars, v0 walk-forward rebuild started (background). Also done: expiry regimes from data (EXPIRY_REGIMES.md), constant-lot decision (D11), hash-chained ledger + verifier (pulled forward from week 6). Open: brokerage and GST rates, special sessions and 2027 calendar, volume units across the Jul 2024 format change, five regime-change hand checks, v0 rebuild running. Tests: 52 dhq tests + 176 earlier.
- Week 3: ❌ not started
- Week 4: ❌ not started (Gate A Sun 22 Nov)
- Week 5: ❌ not started
- Week 6: ❌ not started (Gate B Sun 6 Dec)
- Week 7: ❌ not started (Gate C Sun 13 Dec)
- Week 8: ❌ not started (go live Mon 14 Dec)
- Week 9: ❌ not started
- Week 10: ❌ not started (Gate D Sun 3 Jan)
- Week 11: ❌ not started
- Week 12: ❌ not started (Gate E Sun 17 Jan)
- Week 13: ❌ not started
- Week 14: ❌ not started (exhibition Sun 1 Feb)
