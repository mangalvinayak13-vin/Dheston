# Full-sample run: attribution waterfall (DH1 -> DH2.0)

Generated 2026-10-12 08:10 by `scripts/fs_report.py`. **COMPLETE: all 1,174 test-period days done**.

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Seven steps, each adds one fix to the one before, measured on the same days (implied-vol RMSE, vol points; same-day = in-sample, next-day = parameters carried to day t+1). Paired step changes: mean difference to the previous step with a 95% bootstrap interval over days; p = two-sided paired Wilcoxon against the previous step.

## Next-day error and paired step changes (full sample beside 118-day)

| step | label | full_oos_mean | full_oos_lo | full_oos_hi | d118_oos_mean | d118_oos_lo | d118_oos_hi | full_oos_delta_vs_prev | full_oos_delta_lo | full_oos_delta_hi | d118_oos_delta_vs_prev | d118_oos_delta_lo | d118_oos_delta_hi | full_oos_wilcoxon_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | + IV-space vega-weighted objective | 3.775 | 3.680 | 3.872 | 3.881 | 3.550 | 4.244 | -1.038 | -1.065 | -1.011 | -1.048 | -1.137 | -0.964 | 2.41e-190 |
| 5 | + Merton jumps | 1.201 | 1.147 | 1.256 | 1.254 | 1.106 | 1.415 | -1.592 | -1.668 | -1.517 | -1.662 | -1.943 | -1.412 | 7.86e-192 |
| 1 | + clean data | 4.814 | 4.709 | 4.918 | 4.929 | 4.565 | 5.317 | -0.032 | -0.076 | 0.009 | -0.098 | -0.255 | 0.047 | 0.197 |
| 3 | + global multi-start, kappa2 > kappa1 | 2.708 | 2.615 | 2.801 | 2.838 | 2.531 | 3.181 | -1.067 | -1.102 | -1.032 | -1.043 | -1.151 | -0.936 | 1.99e-188 |
| 4 | + structure/state split, walk-forward | 2.792 | 2.697 | 2.888 | 2.917 | 2.596 | 3.277 | 0.084 | 0.068 | 0.101 | 0.078 | 0.029 | 0.133 | 8.8e-25 |
| 6 | + yesterday's misfit carried | 1.034 | 0.985 | 1.084 | 1.100 | 0.965 | 1.246 | -0.167 | -0.188 | -0.148 | -0.155 | -0.209 | -0.104 | 7.02e-73 |
| ref | DH + jumps, independent daily fits | 1.094 | 1.044 | 1.146 | 1.142 | 1.010 | 1.284 |  |  |  |  |  |  |  |
| 0 | DH1 (1.0 recipe) | 4.846 | 4.744 | 4.948 | 5.027 | 4.680 | 5.393 |  |  |  |  |  |  |  |
| ref | flat Black-Scholes, daily refit, carried | 5.879 | 5.768 | 5.989 | 5.970 | 5.591 | 6.364 |  |  |  |  |  |  |  |
| ref | single Heston, independent daily fits | 3.466 | 3.369 | 3.564 | 3.585 | 3.246 | 3.949 |  |  |  |  |  |  |  |
| ref | time-scaled smile (model-free) | 1.236 | 1.176 | 1.298 | 1.333 | 1.156 | 1.529 |  |  |  |  |  |  |  |
| ref | yesterday's smile (model-free) | 1.468 | 1.394 | 1.544 | 1.585 | 1.348 | 1.843 |  |  |  |  |  |  |  |

## Same-day (in-sample) error and paired step changes

| step | label | full_in_mean | full_in_lo | full_in_hi | d118_in_mean | d118_in_lo | d118_in_hi | full_in_delta_vs_prev | full_in_delta_lo | full_in_delta_hi | d118_in_delta_vs_prev | d118_in_delta_lo | d118_in_delta_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | + IV-space vega-weighted objective | 3.584 | 3.500 | 3.671 | 3.589 | 3.333 | 3.868 | -1.122 | -1.147 | -1.096 | -1.116 | -1.200 | -1.034 |
| 5 | + Merton jumps | 0.958 | 0.921 | 0.998 | 0.994 | 0.893 | 1.102 | -1.696 | -1.770 | -1.625 | -1.689 | -1.910 | -1.480 |
| 1 | + clean data | 4.706 | 4.611 | 4.802 | 4.705 | 4.404 | 5.027 | -0.068 | -0.109 | -0.028 | -0.134 | -0.292 | 0.009 |
| 3 | + global multi-start, kappa2 > kappa1 | 2.521 | 2.435 | 2.607 | 2.555 | 2.312 | 2.812 | -1.063 | -1.101 | -1.026 | -1.034 | -1.149 | -0.920 |
| 4 | + structure/state split, walk-forward | 2.655 | 2.565 | 2.745 | 2.683 | 2.430 | 2.952 | 0.134 | 0.116 | 0.152 | 0.128 | 0.081 | 0.179 |
| 6 | + yesterday's misfit carried | 0.958 | 0.921 | 0.998 | 0.994 | 0.893 | 1.102 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| ref | DH + jumps, independent daily fits | 0.676 | 0.650 | 0.705 | 0.694 | 0.630 | 0.764 |  |  |  |  |  |  |
| 0 | DH1 (1.0 recipe) | 4.774 | 4.676 | 4.874 | 4.839 | 4.551 | 5.144 |  |  |  |  |  |  |
| ref | flat Black-Scholes, daily refit, carried | 5.856 | 5.746 | 5.964 | 5.839 | 5.513 | 6.180 |  |  |  |  |  |  |
| ref | single Heston, independent daily fits | 3.332 | 3.239 | 3.424 | 3.346 | 3.083 | 3.628 |  |  |  |  |  |  |
| ref | time-scaled smile (model-free) |  |  |  |  |  |  |  |  |  |  |  |  |
| ref | yesterday's smile (model-free) |  |  |  |  |  |  |  |  |  |  |  |  |

Mean width of the paired next-day step-change interval: full 0.072 vs 118-day 0.239 vol points.


The original script's own README for the full-sample run (more detail, replication check, data differences, by-year table) is `raw/README.md`; figure `raw/waterfall.png`; per-day numbers `raw/per_day.csv`.

