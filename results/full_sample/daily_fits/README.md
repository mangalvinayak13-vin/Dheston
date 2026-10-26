# Full-sample run: independent daily fits (bs, heston, dh, dhj)

Generated 2026-10-12 07:54 by `scripts/fs_report.py`. **COMPLETE: all 1,174 test-period days done**.

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Independent same-day fits with `dh2.calib.fit_day` (4 starts); same-day = IV RMSE (vol points) of day t's fit on day t, next-day = the same parameters carried to day t+1. Mean over days with 95% bootstrap interval (resampling days).

| model | full_same_day_mean | full_same_day_lo | full_same_day_hi | full_same_day_n_days | d118_same_day_mean | d118_same_day_lo | d118_same_day_hi | d118_same_day_n_days | full_next_day_mean | full_next_day_lo | full_next_day_hi | full_next_day_n_days | d118_next_day_mean | d118_next_day_lo | d118_next_day_hi | d118_next_day_n_days |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bs | 5.856 | 5.746 | 5.964 | 1174 | 5.839 | 5.513 | 6.180 | 118 | 5.879 | 5.768 | 5.989 | 1173 | 5.970 | 5.591 | 6.364 | 118 |
| heston | 3.332 | 3.239 | 3.424 | 1174 | 3.346 | 3.083 | 3.628 | 118 | 3.466 | 3.369 | 3.564 | 1173 | 3.585 | 3.246 | 3.949 | 118 |
| dh | 2.521 | 2.435 | 2.607 | 1174 | 2.555 | 2.312 | 2.812 | 118 | 2.708 | 2.615 | 2.801 | 1173 | 2.838 | 2.531 | 3.181 | 118 |
| dhj | 0.676 | 0.650 | 0.705 | 1174 | 0.694 | 0.630 | 0.764 | 118 | 1.094 | 1.044 | 1.146 | 1173 | 1.142 | 1.010 | 1.284 | 118 |

Interval width (hi - lo), full vs 118-day: bs next-day 0.221 vs 0.774; heston next-day 0.195 vs 0.703; dh next-day 0.186 vs 0.650; dhj next-day 0.102 vs 0.274.

