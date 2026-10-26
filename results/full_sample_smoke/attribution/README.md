# Full-sample run: attribution waterfall (DH1 -> DH2.0)

Generated 2026-10-09 15:29 by `scripts/fs_report.py`. **PARTIAL: 3 of 1,174 test-period days done** (0.3%).

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Seven steps, each adds one fix to the one before, measured on the same days (implied-vol RMSE, vol points; same-day = in-sample, next-day = parameters carried to day t+1). Paired step changes: mean difference to the previous step with a 95% bootstrap interval over days; p = two-sided paired Wilcoxon against the previous step.

## Next-day error and paired step changes (full sample beside 118-day)

| step | label | full_oos_mean | full_oos_lo | full_oos_hi | d118_oos_mean | d118_oos_lo | d118_oos_hi | full_oos_delta_vs_prev | full_oos_delta_lo | full_oos_delta_hi | d118_oos_delta_vs_prev | d118_oos_delta_lo | d118_oos_delta_hi | full_oos_wilcoxon_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | + IV-space vega-weighted objective | 2.801 | 2.105 | 3.556 | 3.881 | 3.550 | 4.244 | -1.147 | -1.329 | -1.021 | -1.048 | -1.137 | -0.964 |  |
| 5 | + Merton jumps | 0.948 | 0.619 | 1.368 | 1.254 | 1.106 | 1.415 | -1.011 | -1.491 | -0.419 | -1.662 | -1.943 | -1.412 |  |
| 1 | + clean data | 3.949 | 3.197 | 4.885 | 4.929 | 4.565 | 5.317 | 0.150 | -0.121 | 0.435 | -0.098 | -0.255 | 0.047 |  |
| 3 | + global multi-start, kappa2 > kappa1 | 1.977 | 1.220 | 2.526 | 2.838 | 2.531 | 3.181 | -0.824 | -1.369 | -0.218 | -1.043 | -1.151 | -0.936 |  |
| 4 | + structure/state split, walk-forward | 1.959 | 1.277 | 2.490 | 2.917 | 2.596 | 3.277 | -0.018 | -0.076 | 0.058 | 0.078 | 0.029 | 0.133 |  |
| 6 | + yesterday's misfit carried | 0.802 | 0.376 | 1.188 | 1.100 | 0.965 | 1.246 | -0.146 | -0.243 | -0.015 | -0.155 | -0.209 | -0.104 |  |
| ref | DH + jumps, independent daily fits | 0.884 | 0.412 | 1.271 | 1.142 | 1.010 | 1.284 |  |  |  |  |  |  |  |
| 0 | DH1 (1.0 recipe) | 3.799 | 3.318 | 4.450 | 5.027 | 4.680 | 5.393 |  |  |  |  |  |  |  |
| ref | flat Black-Scholes, daily refit, carried | 4.743 | 4.456 | 5.259 | 5.970 | 5.591 | 6.364 |  |  |  |  |  |  |  |
| ref | single Heston, independent daily fits | 2.825 | 1.876 | 3.612 | 3.585 | 3.246 | 3.949 |  |  |  |  |  |  |  |
| ref | time-scaled smile (model-free) | 0.866 | 0.502 | 1.217 | 1.333 | 1.156 | 1.529 |  |  |  |  |  |  |  |
| ref | yesterday's smile (model-free) | 1.231 | 0.698 | 2.156 | 1.585 | 1.348 | 1.843 |  |  |  |  |  |  |  |

## Same-day (in-sample) error and paired step changes

| step | label | full_in_mean | full_in_lo | full_in_hi | d118_in_mean | d118_in_lo | d118_in_hi | full_in_delta_vs_prev | full_in_delta_lo | full_in_delta_hi | d118_in_delta_vs_prev | d118_in_delta_lo | d118_in_delta_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | + IV-space vega-weighted objective | 5.559 | 2.533 | 11.137 | 3.589 | 3.333 | 3.868 | -1.028 | -1.361 | -0.692 | -1.116 | -1.200 | -1.034 |
| 5 | + Merton jumps | 1.057 | 0.590 | 1.696 | 0.994 | 0.893 | 1.102 | -3.556 | -8.346 | -1.057 | -1.689 | -1.910 | -1.480 |
| 1 | + clean data | 6.587 | 3.565 | 11.829 | 4.705 | 4.404 | 5.027 | 0.095 | -0.193 | 0.510 | -0.134 | -0.292 | 0.009 |
| 3 | + global multi-start, kappa2 > kappa1 | 4.582 | 1.688 | 9.845 | 2.555 | 2.312 | 2.812 | -0.977 | -1.319 | -0.318 | -1.034 | -1.149 | -0.920 |
| 4 | + structure/state split, walk-forward | 4.613 | 1.647 | 10.042 | 2.683 | 2.430 | 2.952 | 0.031 | -0.064 | 0.198 | 0.128 | 0.081 | 0.179 |
| 6 | + yesterday's misfit carried | 1.057 | 0.590 | 1.696 | 0.994 | 0.893 | 1.102 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| ref | DH + jumps, independent daily fits | 0.569 | 0.384 | 0.862 | 0.694 | 0.630 | 0.764 |  |  |  |  |  |  |
| 0 | DH1 (1.0 recipe) | 6.493 | 3.758 | 11.862 | 4.839 | 4.551 | 5.144 |  |  |  |  |  |  |
| ref | flat Black-Scholes, daily refit, carried | 6.992 | 3.884 | 12.310 | 5.839 | 5.513 | 6.180 |  |  |  |  |  |  |
| ref | single Heston, independent daily fits | 5.627 | 2.798 | 11.079 | 3.346 | 3.083 | 3.628 |  |  |  |  |  |  |
| ref | time-scaled smile (model-free) |  |  |  |  |  |  |  |  |  |  |  |  |
| ref | yesterday's smile (model-free) |  |  |  |  |  |  |  |  |  |  |  |  |

Mean width of the paired next-day step-change interval: full 0.575 vs 118-day 0.239 vol points.


The original script's own README for the full-sample run (more detail, replication check, data differences, by-year table) is `raw/README.md`; figure `raw/waterfall.png`; per-day numbers `raw/per_day.csv`.

