# Full-sample run: independent daily fits (bs, heston, dh, dhj)

Generated 2026-10-09 15:29 by `scripts/fs_report.py`. **PARTIAL: 3 of 1,174 test-period days done** (0.3%).

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Independent same-day fits with `dh2.calib.fit_day` (4 starts); same-day = IV RMSE (vol points) of day t's fit on day t, next-day = the same parameters carried to day t+1. Mean over days with 95% bootstrap interval (resampling days).

| model | full_same_day_mean | full_same_day_lo | full_same_day_hi | full_same_day_n_days | d118_same_day_mean | d118_same_day_lo | d118_same_day_hi | d118_same_day_n_days | full_next_day_mean | full_next_day_lo | full_next_day_hi | full_next_day_n_days | d118_next_day_mean | d118_next_day_lo | d118_next_day_hi | d118_next_day_n_days |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bs | 6.992 | 3.884 | 12.310 | 3 | 5.839 | 5.513 | 6.180 | 118 | 4.743 | 4.456 | 5.259 | 3 | 5.970 | 5.591 | 6.364 | 118 |
| heston | 5.627 | 2.798 | 11.079 | 3 | 3.346 | 3.083 | 3.628 | 118 | 2.825 | 1.876 | 3.612 | 3 | 3.585 | 3.246 | 3.949 | 118 |
| dh | 4.582 | 1.688 | 9.845 | 3 | 2.555 | 2.312 | 2.812 | 118 | 1.977 | 1.220 | 2.526 | 3 | 2.838 | 2.531 | 3.181 | 118 |
| dhj | 0.569 | 0.384 | 0.862 | 3 | 0.694 | 0.630 | 0.764 | 118 | 0.884 | 0.412 | 1.271 | 3 | 1.142 | 1.010 | 1.284 | 118 |

Interval width (hi - lo), full vs 118-day: bs next-day 0.803 vs 0.774; heston next-day 1.736 vs 0.703; dh next-day 1.306 vs 0.650; dhj next-day 0.859 vs 0.274.

