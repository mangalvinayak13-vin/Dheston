# Full-sample run: cross-sectional out-of-sample tests

Generated 2026-10-09 15:29 by `scripts/fs_report.py`. **PARTIAL: 3 of 1,174 test-period days done** (0.3%).

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Held-out implied-vol RMSE (vol points): random 80/20 split by expiry (3 seeds averaged) and fit-on-expiries-<=60-days / score-on-longer. Mean over days with 95% bootstrap interval.

## Per model

| setting | model | full_n_days | d118_n_days | full_mean_iv_rmse | full_ci95_lo | full_ci95_hi | d118_mean_iv_rmse | d118_ci95_lo | d118_ci95_hi | full_ci95_width | d118_ci95_width |
|---|---|---|---|---|---|---|---|---|---|---|---|
| maturity | bs | 3 | 118 | 2.721 | 1.913 | 3.635 | 2.674 | 2.526 | 2.843 | 1.722 | 0.316 |
| maturity | dh | 3 | 118 | 1.983 | 0.855 | 3.716 | 2.022 | 1.804 | 2.268 | 2.860 | 0.464 |
| maturity | dhj | 3 | 118 | 1.769 | 0.755 | 3.448 | 1.410 | 1.239 | 1.619 | 2.693 | 0.380 |
| maturity | heston | 3 | 118 | 0.855 | 0.623 | 1.166 | 1.368 | 1.210 | 1.572 | 0.544 | 0.362 |
| random | bs | 3 | 118 | 6.683 | 4.084 | 11.557 | 5.787 | 5.469 | 6.123 | 7.473 | 0.653 |
| random | dh | 3 | 118 | 4.281 | 1.848 | 9.082 | 2.486 | 2.242 | 2.743 | 7.234 | 0.501 |
| random | dhj | 3 | 118 | 0.503 | 0.337 | 0.697 | 0.705 | 0.639 | 0.780 | 0.360 | 0.141 |
| random | heston | 3 | 118 | 5.224 | 2.459 | 10.103 | 3.245 | 2.980 | 3.523 | 7.645 | 0.543 |

## Paired differences (b minus a; negative = b better)

| setting | model_a | model_b | full_mean_diff_b_minus_a | full_diff_ci95_lo | full_diff_ci95_hi | d118_mean_diff_b_minus_a | d118_diff_ci95_lo | d118_diff_ci95_hi | full_days_b_better | full_n_days | d118_days_b_better | d118_n_days | full_wilcoxon_p | d118_wilcoxon_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| maturity | bs | dh | -0.739 | -1.239 | 0.081 | -0.652 | -0.902 | -0.372 | 2 | 3 | 93 | 118 |  | 2.6e-09 |
| maturity | bs | dhj | -0.953 | -1.513 | -0.187 | -1.264 | -1.472 | -1.022 | 3 | 3 | 109 | 118 |  | 9.64e-19 |
| maturity | bs | heston | -1.867 | -2.469 | -1.291 | -1.306 | -1.514 | -1.063 | 3 | 3 | 108 | 118 |  | 2.28e-18 |
| maturity | dh | dhj | -0.214 | -0.273 | -0.101 | -0.611 | -0.820 | -0.410 | 3 | 3 | 83 | 118 |  | 9.02e-08 |
| maturity | heston | dh | 1.128 | 0.233 | 2.549 | 0.653 | 0.440 | 0.871 | 0 | 3 | 33 | 118 |  | 4.07e-08 |
| maturity | heston | dhj | 0.914 | 0.132 | 2.281 | 0.042 | -0.079 | 0.164 | 0 | 3 | 65 | 118 |  | 0.728 |
| random | bs | dh | -2.402 | -2.496 | -2.236 | -3.301 | -3.471 | -3.138 | 3 | 3 | 118 | 118 |  | 4.21e-21 |
| random | bs | dhj | -6.180 | -10.860 | -3.747 | -5.082 | -5.403 | -4.785 | 3 | 3 | 118 | 118 |  | 4.21e-21 |
| random | bs | heston | -1.459 | -1.950 | -0.975 | -2.542 | -2.725 | -2.367 | 3 | 3 | 118 | 118 |  | 4.21e-21 |
| random | dh | dhj | -3.778 | -8.385 | -1.438 | -1.781 | -2.016 | -1.565 | 3 | 3 | 118 | 118 |  | 4.21e-21 |
| random | heston | dh | -0.943 | -1.261 | -0.546 | -0.759 | -0.825 | -0.693 | 3 | 3 | 115 | 118 |  | 6.02e-21 |
| random | heston | dhj | -4.721 | -9.406 | -1.984 | -2.539 | -2.798 | -2.304 | 3 | 3 | 118 | 118 |  | 4.21e-21 |

Full per-split/per-day detail and the original script's README: `raw/` (`raw/README.md`, `raw/per_day.csv`, `raw/per_split.csv`, `raw/crosssection.png`).

