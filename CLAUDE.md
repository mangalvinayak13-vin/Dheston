## Project rules

Source of truth: `research/CHARTER.md`. Plan: `research/ROADMAP.md`. Start every session by reading those and `research/NEXT.md`, and state the current week and goal.

- Honest numbers only: every number traces to a run ID, commit, data hash and config. Use `results/benchmark_strong` (tuned linear wing ties the model) and `results/pinn2`, not first-round figures.
- Git: `main` stays runnable; work on branches; never force-push or rewrite history; ask before pushing to `main`, before making anything public, and before freezing v1.
- No real money, no real brokerage connection, no real orders; simulation and paper trading only. Secrets live in environment variables or GitHub Actions secrets, never in code or output.
- Data: raw data is immutable and hashed; respect providers' terms and rate limits; cache; ask before any download over 2 GB or any paid data; free data only.
- Holdout is locked in code; unlocking needs the explicit flag, writes `research/HOLDOUT_ACCESS.log`, and happens once with approval.
- Pre-register hypothesis, change, metric and threshold before each experiment; log every trial (failures too); the running trial count feeds the deflated Sharpe ratio.
- Timing is explicit: decide after the close on day t, trade at t+1's close (see DECISIONS D4); features use data up to t only; core logic is test-first with time-travel, canary, label-alignment and known-answer tests.
- Live integrity: v1 never changes after freeze; missed days are recorded as missed; new ideas run in shadow as v2.
- Ask before changing the prediction target, universe or frequency, adding paid data, or unlocking the holdout.
- Keep it light: one package `src/dhq/`, one CLI, YAML configs, fixed seeds, pinned environment; rebuild under about an hour, daily update under 10 minutes.
- Do not move or rename the legacy root scripts; new code goes in `src/dhq/`.
- Every module ships `docs/learn/<module>.md` with viva questions.
- No Co-Authored-By trailers or Claude attribution in commits or PRs.
- Before reporting: run the full tests, then (with approval) a fresh sceptical-reviewer subagent; update RESEARCH_LOG, DECISIONS, ROADMAP status and NEXT; commit.
