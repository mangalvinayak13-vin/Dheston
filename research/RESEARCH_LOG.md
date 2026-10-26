# RESEARCH LOG

Trial counter (feeds the deflated Sharpe ratio). **Current floor: N = 50** (see DECISIONS D6). Rebuild the exact list in week 1.

## 2026-10-26, Phase 0 (no new model trials run)
- Re-ran: tests (171 passed, 14 skipped, 2 xfailed); `python -m dh2.demo`; `python -m dh2.run_all --config configs/nifty.yaml --quick` after downloading 79 NSE files (exit 0, 9.4 min); data feasibility: 79 UDiFF-format files, 5 files for 19 to 23 Oct 2026, 8 old-format files for Oct 2016.
- Did not re-run: the full walk-forward and the trading tests (pickles `data/results/*.pkl` and the raw store are not in git; local folder gone).
- Stored v0 reference numbers: see INVENTORY.md.
- Earlier trials found in the repo (all counted): 8 Reality Check variants; 4 round-2 ideas (baseline + H, M, N); 4 sureness reads; 15 forecast settings; about 8 benchmark variants (`results/benchmark_strong`); tail rule, reserve rule, cost sensitivity, stress days, live OOS (each with a PREREG file).
- Hypotheses pre-registered this week: none. Week 1 pre-registration items are listed in ROADMAP.md.
