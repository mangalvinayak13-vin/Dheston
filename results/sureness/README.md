# Per-trade sureness score (first version)

Script: `scripts/exp_sureness.py`. Logistic regression fitted on 2016-2021 trades only; features known at signal time: log(1 + |edge|), whether the other signal agrees, log(days to expiry),
log(option price relative to that day's median). Score = predicted probability the trade's net P&L at 2% cost per side is positive. Judged on 2022-01-01 on, by quartile of the development-period score.
`buckets_test.csv` has every number; bucket 3 = most sure.

## Result (option only, top-20 contracts per day)
| Entry | Signal | Hit rate per 100, bucket 0 -> 3 | Premium-weighted return, bucket 0 -> 3 | Median trade, bucket 3 |
|---|---|---|---|---|
| same close | rich/cheap | 41.2, 41.6, 45.7, **57.6** | -2.4%, +2.2%, -1.0%, +1.3% | +12.2% |
| next day | rich/cheap | 44.2, 42.1, 42.3, **51.5** | -2.3%, -4.9%, -4.0%, +0.4% | +2.9% |
| same close | forecast | 39.3, 42.6, 45.4, 48.1 | -1.2%, -0.4%, +1.1%, -3.8% | -1.8% |
| next day | forecast | 41.1, 43.6, 42.6, 48.7 | -2.0%, 0.0%, -5.8%, -3.3% | -1.9% |

## Reading
* For the rich/cheap signal the score picks out the trades that win MORE OFTEN: the top quartile wins 57.6 of 100 (same close) and 51.5 of 100 (next day) against 41-44 in the bottom, and its median trade is positive.
* It does NOT reliably pick out trades that earn more money: premium-weighted returns are not ordered across buckets, and for the forecast signal the score is not informative.
* With the one-day delay, only the top rich/cheap bucket is not losing money (+0.4% on premium, inside noise).
* So: "sure" here means "likely to be a winning trade", a modest and signal-specific claim. It must not be presented as a profit guarantee. Version 2 should add the day's fit quality and pattern-memory agreement (not available in the saved trade table).
