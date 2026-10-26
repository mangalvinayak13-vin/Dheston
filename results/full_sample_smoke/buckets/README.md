# Full-sample run: per-bucket in-sample implied-vol errors

Generated 2026-10-09 15:29 by `scripts/fs_report.py`. **PARTIAL: 3 of 1,174 test-period days done** (0.3%).

Days are processed in a fixed seeded order stratified by year (`results/full_sample/order.csv`), so the days done form a random sample of the test period at every stage; numbers below use the finished days only. Method choices (objectives, starts, seeds, budgets) are identical to the 118-day run, which used every 10th test-period day (a subset of these days); `d118_` columns are the existing 118-day results, `full_` columns are this run.

Pooled implied-vol RMSE (vol points) over all quotes of the finished days, by model; bucket cells (moneyness x maturity) are in `bucket_cells_compare.csv`. The script gives no confidence intervals for buckets (quotes within a day are not independent); the larger sample simply pools more days.

| model | full_pooled_iv_rmse_pts | d118_pooled_iv_rmse_pts | full_n_quotes | d118_n_quotes |
|---|---|---|---|---|
| bs | 7.927 | 6.131 | 1411 | 53046 |
| dh | 5.884 | 2.912 | 1411 | 53046 |
| dhj | 0.606 | 0.774 | 1411 | 53046 |
| heston | 6.795 | 3.669 | 1411 | 53046 |
| walk_dh | 5.982 | 3.068 | 1411 | 53046 |
| walk_dhj | 1.155 | 1.154 | 1411 | 53046 |

Over 96 model-cells with at least 40 quotes in both samples, the median absolute change in bucket RMSE (full minus 118-day) is 0.327 vol points, the largest 5.760.


The original script's README for the full sample (highlights, all heat-map tables) is `raw/README.md`; figures `raw/heatmaps_rmse.png`, `raw/heatmaps_counts.png`.

