# F2 part 2: a fairer exact-calibration baseline (32 starts instead of 4)

Script: `scripts/exp_baseline_starts.py` (`run`, then `report`). 118 paired days, same objective, bounds, thinning, soft-L1 loss and max_nfev (120) as `dh2.calib.fit_day`; seed = the day's index.
The first 4 of the 32 random starts ARE the 4-start baseline's starts, so the 32-start cost can never exceed the 4-start cost, and best-of-4/8/16/32 is read off one run.
The accelerated (PINN) method was NOT rerun; its frozen results are read from `results/pinn_calib/per_day.csv`.

## What the numbers say (118 days; RMSE in the units of `results/pinn_calib`)

| Exact baseline | Mean RMSE (95% CI) | Mean cost | Mean exact pricer calls / day |
|---|---|---|---|
| 4 starts | 2.5547 (2.3125, 2.8125) | 36.05 | 1,380 |
| 8 starts | 2.5544 | 36.04 | 2,753 |
| 16 starts | 2.5578 | 36.01 | 5,552 |
| 32 starts | 2.5482 (2.3078, 2.8050) | 35.99 | 11,129 |

* More starts barely help the exact baseline: 32 starts lower the mean cost by 0.11% versus 4 starts (log-cost CI excludes zero but the effect is tiny), and the mean RMSE by 0.0065 (Wilcoxon p = 0.126, not significant). On 81% of days the best of 32 starts is NOT among the first 4, yet only 3 days improve in cost by more than 1% and 1 day by more than 5%.
* Accelerated (PINN-seeded) calibration versus the 32-start baseline: mean RMSE 2.5601 vs 2.5482, difference +0.0119 (95% CI -0.0041 to +0.0283; Wilcoxon p = 0.044, borderline). Mean cost is higher by 0.90% (95% CI 0.60% to 1.27%). 96 of 118 days are within 1% of the baseline cost or better, 7 days are more than 5% worse, and the worst day is 10.9% worse. Versus the 4-start baseline the gap is smaller (+0.79% cost, RMSE difference +0.0054, p = 0.17).
* Speed: ratio of mean wall time is 225x versus 32 starts and 8x versus 4 starts; ratio of exact-pricer calls is 94x and 11.6x. **Use the call ratios as the load-independent figure**: the wall times come from runs made while other jobs shared the machine (mean 1-minute load 9.7 during the 32-start run), so the wall ratios are indicative only.

## Verdict
The stronger baseline is only marginally better than the 4-start one, so the earlier comparison was not unfair to the exact method by much. The accelerated method costs about 0.9% more objective on average, with a few days clearly worse, and is much cheaper in exact-pricer calls. It is not "as accurate as exact on every day".

Files: `per_day.csv`, `baseline_by_starts.csv`, `accelerated_vs_baselines.csv`, `headline.json`, `fig1_more_starts.png`, `fig2_cost_4_vs_32.png`, `fig3_accelerated_vs_baselines.png`.
