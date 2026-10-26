# NEXT (handoff)

State (26 Oct): Phase 0 approved with your answers (DECISIONS.md status block). Week 1 items done: pre-registration (`PREREG_WEEK1.md`, hash in RESEARCH_LOG), trial log (`TRIALS.md`, N = 53), package skeleton + locked holdout + CLI, CI. Branch `charter-phase0`, pushed, not merged.

Still open from Week 1: (none blocking). Verify in week 2: risk-free source and terms, NSE exchange charge (circular NSE/FA/73061), SEBI fee, stamp duty, GST, lot-size history, NSE 2027 calendar (Sun 1 Feb).

Done early in week 2 (26 Oct): `dhq.data.ingest` (SHA-256 manifest), `dhq.costs.charges` + `configs/dhq/costs.yaml` (all rates still unverified), `dhq.backtest.engine`; all tested.

Next three steps (week 2, 2 to 8 Nov):
1. Download the full raw store (old format 2016-10 to 2024-06, UDiFF after; `dh2.fetch_nse_old`, `dh2.fetch_nse`, workers <= 4, about 0.5 GB), write its MANIFEST.json, record source/date/terms.
2. Verify each cost rate against its official source and flip `verified` rows in `configs/dhq/costs.yaml` only after reading it (NSE/FA/73061 first).
3. Contract table: stable contract ID, lot-size history by date, expiry regimes (Thursday weekly to Aug 2025, Tuesday from Sep 2025), trading calendar incl. special sessions; hand-check five regime changes.
Subagent reviewer only at Gate A (Sun 22 Nov) and Gate D, small prompt. No video, no rehearsals.
