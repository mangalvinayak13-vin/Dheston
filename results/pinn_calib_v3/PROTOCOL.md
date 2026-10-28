# PROTOCOL: quality-first PINN-accelerated calibration (v3), written 2026-10-28, BEFORE any real-data run of v3

Question: with quality of the fit as the only criterion (speed reported, never used to choose), how close does the PINN-integrated calibration get to the
best exact fit we can find, for the diffusion model (dh) and, through the Merton mixing (dh2/pinn2/jumpmix.py), for the jump model (dhj, the headline model)?
Nothing below is changed after real results are seen. Anything not listed here is labelled exploratory wherever it appears and is never reported as a win.
Driver: `exp_pinn_calib_v3.py`. Code: `dh2/calib_pinn.py` (QUALITY, QUALITY_J), `dh2/pricegrad.py`, `dh2/pinn2/jumpmix.py`, `dh2/pinn/surrogate.py` (EnsembleSurrogate).

## Days (inherited, nothing re-drawn)
* Design: 52 development days (every 25th trading day before 2022-01-01), as results/pinn_calib. The design stage asserts that every day is before 2022.
* Test: the 118 paired test days (every 10th test trading day, results/svi/sample_days.csv), run ONCE with the frozen choice. Then all 1,174 test days
  (exploratory scale-up, same frozen choice).

## The yardstick (reference optimum)
* Per day and model: 32 scrambled-Sobol starts over the calibrator's whole bounds ('data' mode), the exact recipe's own 4 starts, and every cached solution
  of earlier runs for that day (results/pinn_calib*/params_*.csv, dh test days), each polished by scipy least_squares with the ANALYTIC Jacobian
  (dh2/pricegrad.py) to convergence (ftol = xtol = gtol = 1e-12, max_nfev 2000). Objective, bounds, thinning and loss are those of dh2.calib.fit_day.
* Reported reference cost of a day = the lowest exact cost found by the reference stage OR by any method on that day (so every ratio is >= 0). The number
  of days on which a method beat the reference stage is reported.

## Metrics (every one with the EXACT pricer)
* Primary: mean over days of log(cost / reference cost), with a 95% bootstrap interval over days.
* Also: share of days within 0.1% and within 1% of the reference; the worst day; mean same-day implied-vol RMSE over every quote and its paired difference
  with the reference solution; how often the winning solution came from a surrogate candidate (share_best_from_surrogate); share of box-limited days.
* Reported last, never used to choose: wall time, exact-pricer residual and Jacobian evaluations.

## Methods on test days
* accel: the frozen accelerated fit (surrogate global stage, re-rank, box guard, the exact recipe's starts, converged exact-Jacobian polish).
* exact4_fd: dh2.calib.fit_day as published (4 starts, finite-difference Jacobian, 120 evaluations).
* exact4_conv: the same recipe with the analytic Jacobian, run to convergence (the quality-matched exact competitor).

## Design (development days only)
* Surrogates: the 3-seed 400k hybrid ensemble (results/pinn2 `m1longema400k_hybrid_r3_s0-2`), the 5-seed 400k differential-ANN ensemble
  (`m1long400k_dann_r3_s0-4`), and the wide-box ensemble (results/pinn_wide) if it has passed its own protocol before the design stage runs.
  For dhj each is wrapped in JumpMixSurrogate.
* Configurations: dh 64/128/256 Sobol starts x 2/4 polished surrogate candidates; dhj 32/64/128 x 2/4 (all with re-rank, box guard, day seeds, 4 exact starts,
  converged exact-Jacobian polish).
* Rule: the lowest mean log(cost / reference) over the design days; candidates within 0.0005 of it are tied, and the tie is broken by the worst day, then by the
  mean wall time. Written to frozen_config_<model>.json with the checkpoint paths; the test stage refuses to start without it.
* Clarification (2026-10-28, still before any real-data run): worst days within 0.0005 of each other are tied as well, and the mean wall time decides.
  Found on the synthetic study: every configuration reached the reference on every design day (log ratios of order 1e-12), and the exact worst-day values
  differed only by rounding, which would otherwise have made the choice.
* Clarification (2026-10-28, still before any real-data run): share_best_from_surrogate counts a day for the surrogate when a surrogate-started candidate
  reaches the best cost to within a relative 1e-8. The same optimum reached from both kinds of start differs only by rounding (about 1e-11), and the first
  synthetic day was otherwise credited to the exact starts. Added diagnostic, exploratory and never used to choose: the surrogate candidates alone
  (mean log ratio, shares within 0.1% and 1%), which separates the network's contribution from the exact starts'. Also exploratory: the share of days
  whose best solution lies outside the network's box (share_best_outside_box). On one synthetic day the best solution had rho1 = 0.90, outside
  the box (rho1 at most 0.457), where the network's cost was 9% too high; the global stage cannot reach such a solution, the exact starts did.
  (The commit that added this column said kappa2 = 23 as well: a mislabelled column; kappa2 was 19.0, on the box's edge.)
* Addition (2026-10-28, still before any real-data run), exploratory and never used to choose: the plain exact multi-start, read from the reference
  stage's own runs (`multistart_<model>.csv`). The reference stage's first 32 starts are day-seeded Sobol starts over the whole bounds, each polished to
  convergence, so the best of the first k (k = 4, 8, 12, 16, 32) is what a plain exact fit with k random starts returns; its time is estimated as k times
  the reference stage's mean time per start. Found on the synthetic study: accel beat exact4_conv on one test day (2022-04-18, where exact4_conv ended
  7.9% above the best fit), but 4 Sobol starts found the best fit on all 12 test days, and so did the exact recipe's own 4 starts drawn with the reference
  stage's seed: the miss was the luck of exact4_conv's fixed seed. The table shows whether the network adds anything over spending the same time on
  exact starts.

## Targets (pass / fail, reported either way)
* accel: mean log(cost / reference) <= 0.001; at least 95% of test days within 0.1% of the reference; no day more than 1% worse.

## Honest limits stated in advance
* The parameters are not identified (results/identifiability): equal costs with different parameters are expected and are not failures.
* The jump-model surrogate is exact in the jump dimension only if the diffusion part lies inside the surrogate's box; with the 400k networks most
  jump-model days lie outside it (81.8% of the 2,430 fitted days have a structural parameter outside), so the dhj study is meaningful with the wide-box
  ensemble; the box guard and the exact starts keep it correct (never worse than exact4_conv), not fast.
* A synthetic version (`--synthetic`, results/pinn_calib_v3_synthetic/) runs the same stages on exact jump-model prices plus noise; it checks the
  pipeline and the optimiser, not the market (it has no stale prints, no arbitrage violations, no misspecification for dhj).
