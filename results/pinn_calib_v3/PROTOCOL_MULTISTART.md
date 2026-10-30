# PROTOCOL 2: plain exact multi-start with the analytic Jacobian, written 2026-10-30, BEFORE any run of it

Question: with quality of the fit as the only criterion, how many random starts does a plain exact fit (no network) need to reach the best fit we can find, and does it then meet the targets that the accelerated method (study 1, `PROTOCOL.md`) missed?
Driver: `exp_multistart_v3.py`. Nothing below is changed after results are seen.

## Why this study exists, and what it cannot claim
Study 1 ran once on the 119 real test days and the frozen accelerated method missed all three targets (`README.md`). Its exploratory table `multistart_dh.csv` then showed that a plain exact fit with 16 Sobol starts reached the best known cost on every test day.
So the idea for this method came from looking at the test days. To keep the choice honest:
* the number of starts k is chosen on the 52 DEVELOPMENT days only (before 2022), by the rule below;
* the test run uses FRESH starts (a different Sobol scramble), polished again, not the reference stage's runs, so it can also beat the reference;
* the test days are no longer a pristine hold-out. Whatever this study finds is reported as "second look at the same days" and is never described as a clean out-of-sample test.

## The method (`ms`)
For a day: k scrambled-Sobol starts over the calibrator's whole bounds ('data' mode, `dh2.calib_pinn.sobol_starts`, seed = day ordinal + 7919), plus the exact recipe's own 4 starts (`dh2.calib.starts`, rng(0)); every start polished by scipy least_squares with the analytic Jacobian to convergence (ftol = xtol = gtol = 1e-12, max_nfev 2000), with the objective, bounds, thinning and loss of `dh2.calib.fit_day`; the best cost is returned. The seed differs from the reference stage's seed (day ordinal), so the starts are independent of the yardstick's.

## Design (development days only)
* Grid: k in {4, 8, 16, 32, 64}. One run per development day with 64 Sobol starts + 4 recipe starts; the cost of "k starts" is the best of the first k Sobol starts and the 4 recipe starts (a scrambled Sobol sequence with a fixed seed is prefix-stable, which `exp_multistart_v3.py` asserts).
* Yardstick: per day, the lowest exact cost among the reference stage and every run here (as in study 1).
* Rule, as in study 1: the lowest mean log(cost / reference); candidates within 0.0005 of it are tied; ties go to the lowest worst day (within 0.0005 tied), then to the lowest mean time (the sum of the measured per-start times of the k + 4 starts). Written to `frozen_ms_<model>.json`; the test stage refuses to start without it.

## Test
* The same 119 test days as study 1, run once with the frozen k. The yardstick is the study-1 reference (stage or any method) and also this run's cost, whichever is lower.
* Compared, on the same days, with accel, exact4_conv and exact4_fd from study 1 (cached results, not rerun).
* Metrics as in study 1: mean log(cost / reference) with a 95% bootstrap interval, shares within 0.1% and 1%, the worst day, the implied-vol RMSE paired with the reference, time last. Also the paired difference of log ratios against accel, and the number of days where ms is strictly better or worse than accel (relative difference of cost above 1e-6).
* Targets, as in study 1: mean log ratio at most 0.001; at least 95% of days within 0.1%; no day more than 1% worse. Reported either way.

## Honest limits stated in advance
* The yardstick is itself the best of many exact starts, so every method's ratio is at least 0 by construction, and "reaching the reference" means finding the best basin that these searches find. A better basin that no search finds would not show.
* Times are measured with several days running at once (`--workers`) and are comparable only within one run.
* The unidentified parameters (results/identifiability) mean equal costs with different parameters are expected.
* This study covers the diffusion model on the 119 sampled days. The jump model and the other 1,055 test days are not covered.
