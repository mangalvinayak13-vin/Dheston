# NEXT (handoff)

State: Phase 0 files written on branch `charter-phase0` (not pushed, no PR). Nothing built. Waiting for approval.

Needs your decisions (DECISIONS.md D2 to D10): primary data path NSE bhavcopy; composite definition; execution convention (enter t+1 close); holdout 1 Apr 2026 to freeze; trial floor N = 50; package `src/dhq/`; working title "Sealed Smile".
Also needs: names for roles DATA / RES / VAL / OPS; OK to use a reviewer subagent at Gate A (you stopped agents on 10 Oct); confirm the charter supersedes the cancelled rehearsals/video; check whether Sun 1 Feb is a trading or special session.

First steps after approval (week 1, ends Sun 1 Nov):
1. Reconstruct the trial log from `results/*/PREREG*.md` and commit pre-registration (benchmark, execution convention, risk-free source, cost components, holdout dates with hash, thresholds, Gate B rule).
2. Package skeleton `src/dhq/`, pinned env, CLI skeleton, holdout lock + `research/HOLDOUT_ACCESS.log`, CI (exists).
3. Start week 2 early: ingest to an immutable hashed raw store (`python -m dh2.fetch_nse_old` and `fetch_nse`, workers <= 4), build the dated cost config from official sources.
