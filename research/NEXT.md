# NEXT (handoff)

State (26 Oct): Phase 0 approved with your answers (DECISIONS.md status block). Week 1 items done: pre-registration (`PREREG_WEEK1.md`, hash in RESEARCH_LOG), trial log (`TRIALS.md`, N = 53), package skeleton + locked holdout + CLI, CI. Branch `charter-phase0`, pushed, not merged.

Still open from Week 1: (none blocking). Verify in week 2: risk-free source and terms, NSE exchange charge (circular NSE/FA/73061), SEBI fee, stamp duty, GST, lot-size history, NSE 2027 calendar (Sun 1 Feb).

Next three steps (week 2, 2 to 8 Nov, start now):
1. `dhq.data.ingest`: NSE old + UDiFF files into an immutable store with SHA-256 per file and a manifest hash; test: two clean rebuilds give identical manifest hashes.
2. `dhq.costs.charges`: dated, configurable charge stack with the hand-calculated three-trade known-answer test (exact to the paisa).
3. `dhq.backtest.engine`: explicit timing (decide t, enter t+1 close), known-answer tests (zero signal no trades, hold-benchmark minus costs).
Subagent reviewer only at Gate A (Sun 22 Nov) and Gate D, small prompt. No video, no rehearsals.
