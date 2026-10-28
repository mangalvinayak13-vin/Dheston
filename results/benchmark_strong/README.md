# F2 part 1: stronger model-free benchmarks for the jump model + misfit

Script: `scripts/exp_benchmarks_strong.py` (`svifit`, `tune`, `test`). Same protocol as `scripts/exp_wing_benchmark.py`: every benchmark predicts day t+1 implied vols from day t (the dynamic ones also from t-1, t-2) and nothing later.
All settings were chosen on the DEVELOPMENT years (2016-2021) only and frozen in `frozen_config.json`; the test period (1,173 days, from 2022-01-04) was scored once.

## Frozen settings (chosen on development years)
* (a) linear wings: k = 6 outermost quotes, damping lam = 1.25 (reference k = 3, lam = 1 scored worse on dev: 1.3839 vs 1.3477).
* (b) SVI continuation: on the development subsample the plain linear wing (1.3336) beat SVI everywhere (1.3706) and SVI outside the range (1.3802), so the base for (c) and (d) is the linear wing.
* (c) level shift and (d) own-residual carry: the development grid chose zero weights (lc = phi = psi = 0). **So (c), (d) and (c)+(d) are numerically identical to (a)**; they appear in the table for completeness and are not independent benchmarks.

## Test-period result (1,173 days; model = jump model + misfit; RMSE per day averaged)

| Quotes | Benchmark | Benchmark RMSE | Model RMSE | Model minus benchmark (95% CI) | Verdict |
|---|---|---|---|---|---|
| all | (a) tuned linear wing | 1.0332 | 1.0336 | +0.0004 (-0.0071, +0.0065) | tie |
| all | (b) SVI everywhere | 1.1388 | 1.0336 | -0.1052 | model better |
| all | reference k=3, lam=1 | 1.0781 | 1.0336 | -0.0445 | model better |
| inside quoted range | (a) tuned linear wing | 1.0058 | 1.0180 | +0.0122 (0.0088, 0.0155) | benchmark better |
| inside quoted range | (b) SVI everywhere | 0.9900 | 1.0180 | +0.0280 (0.0181, 0.0388) | benchmark better |
| outside quoted range | (a) tuned linear wing | 1.2222 | 1.0996 | -0.1226 (-0.1665, -0.0869) | model better |
| outside quoted range | (b) SVI | 1.7654 | 1.0996 | -0.6658 | model better |

## Verdict
* Against the strongest benchmark, the overall accuracy is a tie (the interval contains zero). The earlier "model beats the benchmark" claim holds against the reference linear wing and against SVI, but NOT against the tuned linear wing taken over all quotes.
* The model's advantage is outside the quoted range (extrapolation to wings): better by 0.12 vol points on average, ahead on 70% of days. Inside the quoted range the tuned benchmarks are slightly better (by 0.012, and SVI by 0.028).
* The paired signed-rank test on the overall tie row gives p = 3.9e-5 although the mean difference is about zero (the model is ahead on 60% of days). The two disagree; the interval on the mean difference, not the p-value, is the verdict used here. Reason (checked from `per_day.csv`, model minus tuned linear wing per day): the signed-rank test responds to the typical day, the interval to the average. The median daily difference is -0.0114 and the model is ahead on 709 of 1,173 days (average -0.052); the benchmark is ahead on the other 464 days by +0.081 on average, which brings the mean to +0.0004. The model is slightly better on a typical day and the benchmark wins by more on its bad days; the verdict stays the interval on the mean.

Files: `summary.csv`, `per_day.csv`, `dev_grid.csv`, `sensitivity_test_k_lam.csv`, `frozen_config.json`, `fig1_model_minus_benchmark.png`, `fig2_rmse_by_benchmark.png`, `fig3_wing_grid_test.png`.
