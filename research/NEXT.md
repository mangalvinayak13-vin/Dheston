# NEXT (handoff)

State (26 Oct): Phase 0 approved with your answers (DECISIONS.md status block). Week 1 items done: pre-registration (`PREREG_WEEK1.md`, hash in RESEARCH_LOG), trial log (`TRIALS.md`, N = 53), package skeleton + locked holdout + CLI, CI. Branch `charter-phase0`, pushed, not merged.

Still open from Week 1: (none blocking). Verify in week 2: risk-free source and terms, NSE exchange charge (circular NSE/FA/73061), SEBI fee, stamp duty, GST, lot-size history, NSE 2027 calendar (Sun 1 Feb).

Done early in week 2 (26 Oct): `dhq.data.ingest` (SHA-256 manifest), `dhq.costs.charges` + `configs/dhq/costs.yaml` (all rates still unverified), `dhq.backtest.engine`; all tested.

Also done 26 Oct: full raw store (2,482 days, hash 705b3b9a…426a, in the permanent clone `data/nse_index`, with MANIFEST.json), STT/SEBI/stamp/exchange rates verified from NSE sources, data-quality report (DATA_QUALITY.md), expiry regimes from data (EXPIRY_REGIMES.md), contract table + quality code, no fills on zero-volume days, sealed hash-chained ledger + verifier (`python -m dhq verify-ledger`), constant 65-unit lot (D11). 52 dhq tests.
Running in background: v0 rebuild (`run_all --stages walk_dhj,forecasts_dhj` from the permanent clone with `configs/nifty_w6.yaml`, started 21:01, log `$CLAUDE_JOB_DIR/tmp/v0_rebuild.log`, results `data/results/walk_dhj_main.pkl`, `hyb_dhj_main.pkl`). When done: run `trading_tests` stage, then compare to the stored v0 tables (they must reproduce or the difference must be explained).

Next three steps:
1. When the rebuild finishes: reproduce the stored v0 numbers; then re-score the v0 signals through the new engine (t+1 close entry, zero-volume refusal, verified costs) for bias-waterfall steps 1 to 4. Pre-register that run first (no new trial if it only re-scores v0).
2. Still unverified costs: brokerage (decide the broker assumption) and GST (read the notification); special sessions and the 2027 NSE calendar; volume units across the Jul 2024 format change.
3. Feature/label framework (week 3) with time-travel and canary tests; then CPCV/DSR/PBO (week 4).
Subagent reviewer only at Gate A (Sun 22 Nov) and Gate D, small prompt. No video, no rehearsals.
