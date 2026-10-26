# TRIAL LOG (feeds the deflated Sharpe ratio)

Rebuilt 26 Oct 2026 from `results/*/PREREG*.md`, `results/trading_reality_check/README.md`, `results/sureness/README.md` and `results/benchmark_strong/README.md`. Counted per distinct configuration scored on the 2022+ test period. Where a file lists only a family, I count conservatively and say so.

| Source | Trials counted | Note |
|---|---|---|
| Reality Check (`results/trading_reality_check/README.md`) | 8 | 2 signals x 2 holdings x 2 entry rules; thresholds tuned on 2016 to 2021; earlier unlogged exploratory settings (top-5 vs top-20, thresholds) exist |
| Round 2 ideas (`PREREG2.md`) | 4 | baseline + H, M, N |
| Tail-risk rule (`tail_rule/PREREG.md`) | 5 | R0 to R4 |
| More contracts (`trading_more/PREREG.md`) | 2 | top-50 same close and next day |
| Cost sensitivity (`cost_sensitivity/PREREG.md`) | 4 | costs 0/1/2/5% in `trade_test.py:38`, treated as one family of 4 |
| Sureness score (`sureness/README.md`) | 4 | 2 entry rules x 2 signals, quartile reads |
| Forecast settings (README finding) | 15 | 15 jump-model runs with different windows/refits/priors/bounds |
| Benchmark variants (`benchmark_strong`) | 8 | edge value, linear wing x2, SVI x2, level shift, own residual, stacked |
| Live OOS and stress days | 3 | live_oos runs 1 and 2, stress days (surrogate tests; counted for caution, not strategy trials) |
| **Subtotal listed** | **53** | |

Floor used in the DSR: **N = 53** (rounded from the list; the earlier "50" in DECISIONS D6 is superseded by this count). Unlogged earlier settings mean the true number is higher, so the DSR reported will be an optimistic bound and is labelled that way. Every new run adds 1 (tracked in RESEARCH_LOG.md).

Useful finding: `results/live_oos/PREREG.md` mentions a cloud recorder (repo `dh-live-chain`) saving Upstox chains with bid and ask; its bid-ask data can calibrate the spread estimate in the cost model (check coverage and how long it has run in week 2).
