# RESEARCH LOG

Trial counter (feeds the deflated Sharpe ratio). **Current floor: N = 50** (see DECISIONS D6). Rebuild the exact list in week 1.

## 2026-10-26, Phase 0 (no new model trials run)
- Re-ran: tests (171 passed, 14 skipped, 2 xfailed); `python -m dh2.demo`; `python -m dh2.run_all --config configs/nifty.yaml --quick` after downloading 79 NSE files (exit 0, 9.4 min); data feasibility: 79 UDiFF-format files, 5 files for 19 to 23 Oct 2026, 8 old-format files for Oct 2016.
- Did not re-run: the full walk-forward and the trading tests (pickles `data/results/*.pkl` and the raw store are not in git; local folder gone).
- Stored v0 reference numbers: see INVENTORY.md.
- Earlier trials found in the repo (all counted): 8 Reality Check variants; 4 round-2 ideas (baseline + H, M, N); 4 sureness reads; 15 forecast settings; about 8 benchmark variants (`results/benchmark_strong`); tail rule, reserve rule, cost sensitivity, stress days, live OOS (each with a PREREG file).
- Hypotheses pre-registered this week: none. Week 1 pre-registration items are listed in ROADMAP.md.

## 2026-10-26, week 1 pre-registration (committed)
- `research/PREREG_WEEK1.md` SHA-256 at commit time: a56245d4d71b592763b600984cf7005cbe221975309cbdf126e76d51d282cffe
- Trial floor now N = 53 (research/TRIALS.md).
- Built: `src/dhq/` skeleton, `src/dhq/holdout.py` (locked holdout 2026-04-01..2026-12-11, test-first), `python -m dhq holdout-status`. Tests 176 passed.
- New model trials this week: 0.

## 2026-10-26, week 2 engineering (early start; no model trials)
- Built test-first: `dhq.data.ingest` (manifest of 92 real NSE files: three runs gave the same hash 11f74db45f5c67766e7cdd4aba29935fb158ab779c10c80303785c143a590326; this is a partial store: Oct 2016 days, Jan to Apr 2025, Oct 2026), `dhq.costs.charges`, `configs/dhq/costs.yaml` (all rates unverified), `dhq.backtest.engine`.
- Known-answer tests pass: three hand-calculated trades match to the paisa (net total Rs 580.09 on test rates, not real rates); zero signal makes no trades; decision-day and post-exit prices never used.
- Mutation check: moving entry to the decision day made 5 engine tests fail, then restored.
- New model trials: 0 (N stays 53).

## 2026-10-26, cost rates verified against primary sources
- Read NSE circulars FA/73061, FATAX/73524, 63809, 56235, 32385, 43604 and NSE's investor levies page; STT history, exchange charge from 1 Mar 2026, SEBI fee and stamp duty are now `verified: true` in `configs/dhq/costs.yaml` with the source named per row. Tests pin the STT history and the 2026 exchange charge (33 dhq tests pass).
- Full raw store complete: 2,482 trading days, 519 MB, manifest hash 705b3b9a13e990250c45aa5c8eb9da66ba2fbd45cd3883ba049d186e878c426a (identical on two runs). Data-quality report in DATA_QUALITY.md / data_quality.json: all integrity counts zero; only 29.0% of 5.28M contract-days traded (10.5% in 2016 to 58.8% in 2025). Engine now refuses fills on zero-volume days (tested). 42 dhq tests.
- v0 rebuild started 21:01 (surfaces, then jump-model walk-forward and forecast variants, 6 workers via a temporary config copy `configs/nifty_w6.yaml` in the permanent clone; reproduces existing results, adds 0 trials).
- v0 rebuild finished (67 min): forecast reproduces within 0.005 vol points but not bit-for-bit; trading tests do not reproduce (trade counts differ 3x). Details and the rebuilt files: `research/v0_rebuild/`. 0 new trials. Ledger (hash chain + verifier) and expiry regimes added, 52 dhq tests.
- Determinism audit: walk-forward fit is deterministic for fixed inputs (identical eta on a repeat), but a 5-day chunk-boundary shift changes eta by median 0.89 while forecasts barely change; the rebuild differences come from boundaries moving with the longer series (REPRODUCTION.md). 0 trials.
- D13 executed: pre-2016 store downloaded (2008-01-02 to 2016-09-30, 2,154 days, 244 MB, manifest 817562fdae7b5c03c8dca847cb662990cddd5609b6f0498f6b7114f2500f002e); locked in `src/dhq/holdout.py` (53 dhq tests); never opened for results. Quality: only 13.0% of contract-days traded; one explained exception (100 rows on 28 Nov 2008); two NSE format quirks handled by wrapper.
- Started the full raw-data download (2016-10 to 2026-10-23, free NSE archive files, workers 3, to the permanent clone `data/nse_index`, about 0.5 GB expected, under the 2 GB limit); manifest to be written when complete.
