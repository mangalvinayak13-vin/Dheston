# Full-sample run: cross-sectional out-of-sample tests

Generated 2026-10-14 01:15 by `scripts/fs_report.py`. **COMPLETE: all 1,174 test-period days done**.

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Held-out implied-vol RMSE (vol points): random 80/20 split by expiry (3 seeds averaged) and fit-on-expiries-<=60-days / score-on-longer. Mean over days with 95% bootstrap interval.

## Per model

| setting | model | full_n_days | d118_n_days | full_mean_iv_rmse | full_ci95_lo | full_ci95_hi | d118_mean_iv_rmse | d118_ci95_lo | d118_ci95_hi | full_ci95_width | d118_ci95_width |
|---|---|---|---|---|---|---|---|---|---|---|---|
| maturity | bs | 1174 | 118 | 2.733 | 2.684 | 2.783 | 2.674 | 2.526 | 2.843 | 0.099 | 0.316 |
| maturity | dh | 1174 | 118 | 2.145 | 2.070 | 2.222 | 2.022 | 1.804 | 2.268 | 0.152 | 0.464 |
| maturity | dhj | 1174 | 118 | 1.457 | 1.397 | 1.519 | 1.410 | 1.239 | 1.619 | 0.122 | 0.380 |
| maturity | heston | 1174 | 118 | 1.417 | 1.358 | 1.476 | 1.368 | 1.210 | 1.572 | 0.118 | 0.362 |
| random | bs | 1174 | 118 | 5.810 | 5.703 | 5.918 | 5.787 | 5.469 | 6.123 | 0.215 | 0.653 |
| random | dh | 1174 | 118 | 2.467 | 2.384 | 2.549 | 2.486 | 2.242 | 2.743 | 0.165 | 0.501 |
| random | dhj | 1174 | 118 | 0.677 | 0.650 | 0.706 | 0.705 | 0.639 | 0.780 | 0.056 | 0.141 |
| random | heston | 1174 | 118 | 3.263 | 3.172 | 3.350 | 3.245 | 2.980 | 3.523 | 0.178 | 0.543 |

## Paired differences (b minus a; negative = b better)

| setting | model_a | model_b | full_mean_diff_b_minus_a | full_diff_ci95_lo | full_diff_ci95_hi | d118_mean_diff_b_minus_a | d118_diff_ci95_lo | d118_diff_ci95_hi | full_days_b_better | full_n_days | d118_days_b_better | d118_n_days | full_wilcoxon_p | d118_wilcoxon_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| maturity | bs | dh | -0.588 | -0.670 | -0.504 | -0.652 | -0.902 | -0.372 | 863 | 1174 | 93 | 118 | 1.11e-59 | 2.6e-09 |
| maturity | bs | dhj | -1.276 | -1.347 | -1.203 | -1.264 | -1.472 | -1.022 | 1072 | 1174 | 109 | 118 | 5.27e-155 | 9.64e-19 |
| maturity | bs | heston | -1.316 | -1.386 | -1.244 | -1.306 | -1.514 | -1.063 | 1074 | 1174 | 108 | 118 | 4.96e-157 | 2.28e-18 |
| maturity | dh | dhj | -0.689 | -0.753 | -0.626 | -0.611 | -0.820 | -0.410 | 875 | 1174 | 83 | 118 | 4.53e-82 | 9.02e-08 |
| maturity | heston | dh | 0.728 | 0.661 | 0.796 | 0.653 | 0.440 | 0.871 | 330 | 1174 | 33 | 118 | 6.36e-77 | 4.07e-08 |
| maturity | heston | dhj | 0.040 | -0.007 | 0.086 | 0.042 | -0.079 | 0.164 | 596 | 1174 | 65 | 118 | 0.656 | 0.728 |
| random | bs | dh | -3.343 | -3.399 | -3.285 | -3.301 | -3.471 | -3.138 | 1174 | 1174 | 118 | 118 | 1.41e-193 | 4.21e-21 |
| random | bs | dhj | -5.133 | -5.235 | -5.032 | -5.082 | -5.403 | -4.785 | 1174 | 1174 | 118 | 118 | 1.41e-193 | 4.21e-21 |
| random | bs | heston | -2.547 | -2.607 | -2.489 | -2.542 | -2.725 | -2.367 | 1173 | 1174 | 118 | 118 | 1.43e-193 | 4.21e-21 |
| random | dh | dhj | -1.790 | -1.866 | -1.716 | -1.781 | -2.016 | -1.565 | 1171 | 1174 | 118 | 118 | 1.45e-193 | 4.21e-21 |
| random | heston | dh | -0.795 | -0.815 | -0.775 | -0.759 | -0.825 | -0.693 | 1160 | 1174 | 115 | 118 | 3.99e-193 | 6.02e-21 |
| random | heston | dhj | -2.586 | -2.669 | -2.503 | -2.539 | -2.798 | -2.304 | 1174 | 1174 | 118 | 118 | 1.41e-193 | 4.21e-21 |

Full per-split/per-day detail and the original script's README: `raw/` (`raw/README.md`, `raw/per_day.csv`, `raw/per_split.csv`, `raw/crosssection.png`).

