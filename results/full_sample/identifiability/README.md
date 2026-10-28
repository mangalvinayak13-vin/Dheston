# Full-sample run: identifiability (dh and dhj, 16-start fits, Jacobian conditioning, bounds, distinct optima)

Generated 2026-10-14 01:24 by `scripts/fs_report.py`. **COMPLETE: all 1,174 test-period days done**.

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Summary statistics per model are means/medians/shares over days (the script reports no intervals for them). Per-parameter bound shares are in `parameter_compare.csv`.

| model | statistic | full | d118 |
|---|---|---|---|
| dh | days | 1174.000 | 118.000 |
| dh | median_cond_colnorm_ls | 80.878 | 76.154 |
| dh | median_cond_range_ls | 1346.909 | 1286.088 |
| dh | median_effective_rank_ls | 9.000 | 9.000 |
| dh | share_params_within_2pct_of_bound | 0.419 | 0.410 |
| dh | share_days_with_a_param_at_bound | 1.000 | 1.000 |
| dh | share_params_within_0p3pct_of_bound | 0.309 | 0.311 |
| dh | mean_starts_within_1pct_of_best | 11.612 | 12.169 |
| dh | mean_distinct_sets_tol5 | 1.218 | 1.271 |
| dh | share_days_2plus_distinct_sets_tol5 | 0.154 | 0.161 |
| dh | median_param_se_over_range_ls | 0.208 | 0.213 |
| dhj | days | 1174.000 | 118.000 |
| dhj | median_cond_colnorm_ls | 380.247 | 529.124 |
| dhj | median_cond_range_ls | 9986.974 | 19412.147 |
| dhj | median_effective_rank_ls | 11.000 | 11.000 |
| dhj | share_params_within_2pct_of_bound | 0.402 | 0.387 |
| dhj | share_days_with_a_param_at_bound | 1.000 | 1.000 |
| dhj | share_params_within_0p3pct_of_bound | 0.275 | 0.267 |
| dhj | mean_starts_within_1pct_of_best | 11.590 | 11.390 |
| dhj | mean_distinct_sets_tol5 | 1.578 | 1.500 |
| dhj | share_days_2plus_distinct_sets_tol5 | 0.316 | 0.297 |
| dhj | median_param_se_over_range_ls | 0.118 | 0.124 |

All statistics: `summary.csv`. Original script README for the full sample: `raw/README.md`; figure `raw/identifiability.png`.

