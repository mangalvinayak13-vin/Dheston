# Full-sample run: PINN-accelerated calibration (frozen method, test stage)

Generated 2026-10-09 15:29 by `scripts/fs_report.py`. **PARTIAL: 3 of 1,174 test-period days done** (0.3%).

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

The frozen configuration (`results/pinn_calib/frozen_config.json`, chosen on development days) is applied unchanged. Exact = Phase-3 recipe with the exact pricer; accelerated = surrogate stage + exact re-rank/correction + polish. Intervals are 95% bootstrap over days.

**Timing caveat:** the wall-clock speed-ups depend on machine load; this run shares the laptop with a GPU/CPU-heavy tuning job, so absolute seconds are not comparable to the 118-day run; the call ratio (number of exact pricer calls) is load-independent. Load per day is recorded in `raw/per_day.csv` and summarised in `raw/timing_by_load.csv`.

| metric | full | d118 |
|---|---|---|
| rmse_mean.exact | 4.5824 | 2.5547 |
| rmse_mean.accel | 4.5824 | 2.5601 |
| rmse_mean.surrogate_only | 4.6255 | 2.5541 |
| rmse_mean.exact_polish_from_phase3_starts | 5.0129 | 2.8370 |
| rmse_mean.accel_without_rerank | 4.6186 | 2.5447 |
| rmse_median.exact | 2.2146 | 2.2186 |
| rmse_median.accel | 2.2147 | 2.2285 |
| rmse_median.surrogate_only | 2.2997 | 2.1315 |
| rmse_median.exact_polish_from_phase3_starts | 2.2859 | 2.4521 |
| rmse_median.accel_without_rerank | 2.3231 | 2.1771 |
| speedup_wall_total.est | 5.9291 | 8.0248 |
| speedup_wall_total.lo | 5.4913 | 7.4301 |
| speedup_wall_total.hi | 6.3400 | 8.6721 |
| speedup_cpu_total.est | 5.3561 | 7.3380 |
| speedup_cpu_total.lo | 5.1257 | 6.8003 |
| speedup_cpu_total.hi | 5.6091 | 7.9173 |
| speedup_wall_median_per_day.est | 5.8537 | 6.7339 |
| speedup_wall_median_per_day.lo | 5.4913 | 6.3246 |
| speedup_wall_median_per_day.hi | 6.3400 | 7.5521 |
| speedup_wall_mean_per_day.est | 5.8950 | 8.1832 |
| speedup_wall_mean_per_day.lo | 5.4913 | 7.5497 |
| speedup_wall_mean_per_day.hi | 6.3400 | 8.8640 |
| call_ratio.est | 9.5457 | 11.6354 |
| call_ratio.lo | 8.7456 | 10.7304 |
| call_ratio.hi | 11.1290 | 12.6154 |
| load.loadavg1_before_mean | 11.3232 | 1.7050 |
| load.loadavg1_before_min | 10.2168 | 1.0728 |
| load.loadavg1_before_max | 11.9326 | 4.4180 |
| load.other_python_cpu_pct_mean | 419.0667 | 11.8424 |
| worse_days.n_worse | 0.0000 | 30.0000 |
| worse_days.n_better | 0.0000 | 11.0000 |
| worse_days.n | 3.0000 | 118.0000 |
| worse_days.worse_rmse_by_more_than_0.1 | 0.0000 | 7.0000 |
| worse_days.worse_rmse_by_more_than_0.5 | 0.0000 | 1.0000 |
| worse_days.max_rmse_excess | 8.343e-05 | 0.5200 |
| worse_days.max_cost_ratio | 1.0002 | 1.1090 |
| worse_days.min_cost_ratio | 1.0000 | 0.9327 |
| n_days | 3.0000 | 118.0000 |
| box_exact_inside_share | 1.0000 | 0.8390 |
| share_days_with_quotes_beyond_tau_0.6 | 0.6667 | 0.9237 |
| mean_share_quotes_beyond_box | 0.0680 | 0.0962 |

All headline numbers: `summary.csv`. Tables/figures from the original report stage: `raw/` (e.g. `raw/accuracy_paired.csv`, `raw/speedup.csv`, `raw/fig*.png`).

