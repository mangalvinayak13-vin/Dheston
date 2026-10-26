# Trading edge versus data snooping (White's Reality Check)

Script: `scripts/exp_reality_check.py`. Variants: 2 signals x 2 holdings x 2 entry rules = 8, thresholds chosen on 2016-2021, scored 2022-01-01 on at 2% cost per side
(top-20 contracts per day, `data/results/trades_dhj_main_top20*.pkl`). Daily return on the stake = premium-weighted net return of that day's signalled trades; no trade = 0.
Null hypothesis: no variant has a positive mean. Stationary bootstrap, 5,000 draws, mean block 10 days. 1,139 days.

| Variant | Mean daily return on stake | Daily SD | Annualised Sharpe-like ratio |
|---|---|---|---|
| rich/cheap, option only, same close | +4.33% | 37.4% | 1.84 |
| rich/cheap, hedged, same close | +1.96% | 35.5% | 0.88 |
| forecast, option only, same close | +2.25% | 54.2% | 0.66 |
| forecast, hedged, same close | +0.83% | 46.6% | 0.28 |
| rich/cheap, option only, next-day entry | +1.04% | 49.8% | 0.33 |
| rich/cheap, hedged, next-day entry | -2.06% | 49.2% | -0.67 |
| forecast, option only, next-day entry | -0.13% | 44.6% | -0.05 |
| forecast, hedged, next-day entry | -2.89% | 17.4% | -2.64 |

Reality Check p-value for the best variant (rich/cheap, option only, same close): **0.0056 over all 8 variants** (0.0058 over the 4 same-close variants).

## What this does and does not say
* The best same-close variant is unlikely to be the luckiest of eight draws from no-edge strategies (p < 0.01).
* It does NOT show the edge can be traded: the same-close entry uses the closing print on both sides, and with a one-day delay the best variant's mean falls to +1.04% with no significant edge (and the others are negative). The same-close edge may partly be a closing-price artefact.
* Daily returns are on premium (option price) and very noisy (daily SD 17-54%); the Sharpe-like ratios are on that stake, not on a real account, and ignore margin, lot sizes, tax and slippage beyond the 2% cost.
* Only 8 variants are counted. Earlier exploratory settings (thresholds, top-5 versus top-20) were not all logged, so the true number of looks may be larger; the p-value is a lower bound on the snooping adjustment.

## Round 2: three pre-registered ideas (11 Oct 2026; `PREREG2.md` written before the run, `scripts/exp_trading_ideas.py`, run once)
Tables: `ideas2_results.csv`, `ideas2_pnl_rs1lakh.csv`, `ideas2_selected.json`. Same data, 2% cost per side, test = 2022 onwards. Parameters of H and N were chosen on development days only (H: T_days<=15; N: premium >= Rs 20 same-close, Rs 2 next-day).
| Same-close entry | Mean daily return on stake | Difference vs baseline (98.3% lower bound) | Beats luck | Rs 5,000/day, 2022-26 total (95% interval) |
|---|---|---|---|---|
| Baseline (rich/cheap, option only) | +4.29% | n/a | yes (random trades average -2.3%) | +Rs 2,46,784 (1,19,703 to 3,76,011) |
| H horizon-matched | +4.27% | -0.02 (lower bound -0.47) | yes | +Rs 2,45,715 |
| M memory agreement | +2.42% | -1.87 (-2.92) | yes | +Rs 1,39,344 |
| N noise filter | +1.29% | -3.00 (-4.25) | yes | +Rs 73,946 |
* **None of the three adds value over the baseline** (success rule failed on (a) and (b) for all). M and N make it clearly worse; H is identical to the baseline.
* Next-day entry: H is +1.77% against +1.29% for the baseline, but the gain is not significant (lower bound -0.03). The next-day baseline itself stays weak (Rs 58,990 total, interval -1,07,983 to +2,14,583), and 2022 loses money in every variant.
* The luck test confirms only that the baseline signal is better than random trades; it does not show any of the three ideas helps. The "memory agreement" result also says the pattern-memory forecast carries no extra information beyond rich/cheap in this test.
* Shorts are assumed to need capital equal to the premium (optimistic); no margin, tax or slippage beyond the 2% cost.
