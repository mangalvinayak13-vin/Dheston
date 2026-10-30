# PINN-integrated calibration v3: quality first

**Status: the real-data diffusion study (dh) has been run once, and the frozen method FAILED all three pre-registered targets (below). The jump-model study (dhj) has NOT been run.**
It needs the wide-box surrogate (results/pinn_wide), which is untrained. Run it with `bash run_v3.sh calib dhj`.
The pre-registered protocol is `PROTOCOL.md`.

## Real-data result, diffusion model (`headline_dh.json`, `quality_dh.csv`, `per_day_dh.csv`, `multistart_dh.csv`)

Run once on the Mac. The frozen choice (`frozen_config_dh.json`) is the 3-seed 400k hybrid ensemble with 64 starts and 4 polished candidates. The test list has 119 days, not the 118 of the protocol.

| | accel (frozen) | exact4_conv | exact4_fd |
|---|---|---|---|
| mean log(cost / reference) | 0.0032 (95% interval 0.0011 to 0.0058) | 0.0042 | 0.0042 |
| days within 0.1% of the reference | 94.1% | 89.1% | 89.1% |
| days within 1% | 94.1% | 91.6% | 91.6% |
| worst day | 8.6% | 8.6% | 8.6% |
| mean time per day, with 6 days running at once | 7.8 s | 3.5 s | 10.1 s |

- **Targets (mean at most 0.001; at least 95% of days within 0.1%; worst day at most 1%): all three missed.** The outcome stands as reported.
- accel beat the exact recipe's 4 starts, missing 7 days against 13, but not by enough.
- **All 7 days that accel missed have their best fit outside the network's box** (rho1 or rho2 near the calibrator's bounds, as found earlier). The network cannot propose starts there, and the exact starts did not reach it. 17.6% of all days have their best fit outside the box.
- The network's candidates alone: mean 0.0055, 87.4% of days within 0.1%.
- **Exploratory (`multistart_dh.csv`, never used to choose): a plain exact fit with k day-seeded Sobol starts, from the reference stage's own runs.** Within 0.1% of the best known cost: k = 4, 92.4%; k = 8, 96.6% (mean 0.0017, about 6.7 s); k = 12, 98.3% (about 10 s); k = 16, 100% (about 13.5 s). The reference is itself the best of these starts, so this comparison favours them; and no method beat the reference on any day.
- Design: the chosen setting won by one design day (mean 0.00009 against about 0.0013 for the others, which each missed the same day by 6.8%).


## Study 2: plain exact multi-start (`PROTOCOL_MULTISTART.md`, written before any run)

Code: `exp_multistart_v3.py`; on the Mac `PINNCAL3_WORKERS=6 bash run_v3.sh multistart dh`. **Not yet run on real data.**
Synthetic check only (`results/pinn_calib_v3_synthetic/ms_*_dh.csv`, 12 design and 12 test days): every k from 4 to 64 reached the best fit on every design day, so the rule froze k = 4. On the test days it reached the best fit on all 12, in 5.8 s a day against 18.6 s for the accelerated fit (times measured with 4 days running at once).

## What changed relative to results/pinn_calib (v1) and the hybrid re-runs

| | v1 (results/pinn_calib) | v3 (this folder) |
|---|---|---|
| choice of the design | cheapest wall time within 0.01 log-cost of the best | lowest mean log(cost / reference); time only breaks ties |
| yardstick | the 4-start exact fit (finite differences, 120 evaluations) | the best exact cost found by 36+ starts polished to convergence with the analytic Jacobian, or by any method |
| exact polish | 10 evaluations, finite-difference Jacobian; ran out of budget on 115 of 118 days | analytic Jacobian (`dh2/pricegrad.py`), run to convergence (tolerance 1e-12) |
| surrogate | one network (`final.pt`, real held-out error 0.052 vol points) | seed ensembles of results/pinn2 (400k hybrid: 0.0060; 400k differential ANN: 0.0065), or the wide-box ensemble |
| optimum outside the box (16% of days) | no detection; 26-47% of those days end more than 1% worse | box guard: candidates held by the box get exact starts across the face |
| starts | the same Sobol seed every day | day-seeded Sobol, plus the exact recipe's own 4 starts in the polish set (never worse than that recipe) |
| models | diffusion only | diffusion and the jump model (headline), the latter through exact Merton mixing (`dh2/pinn2/jumpmix.py`) |

## Measured so far (synthetic or exact-pricer checks only)

- **Analytic Jacobian (synthetic surfaces, `tests/test_pricegrad.py`, timing in this session):**
  - It equals central finite differences of the project pricer.
  - It costs 2-3 residual evaluations per Jacobian, against 10 (dh) and 13 (dhj) for finite differences.
  - From the same 4 starts on a noisy synthetic surface, the converged polish reached equal or lower cost on every start (dh 4.94401 against 4.94540 on one start). It took 3-4x less time than the 120-evaluation finite-difference fit.
- **Merton mixing:** see `results/pinn_jumpmix/README.md`.
- **Where the best diffusion fit lies, relative to the network's box.** The global stage only searches inside the box, so a best fit outside it can be found only by the exact starts.
  - Real NIFTY data, the exact fits of the 118 test days (`results/pinn_calib_hybrid400/params_exact.csv`): 19 days (16.1%) lie outside the results/pinn2 box, and 9 days (7.6%) outside the wide box (results/pinn_wide).
  - The 9 days outside the wide box have rho1 on its upper bound +0.98 (6 days) or rho2 above -0.0725 (3 days).
  - On the 6 rho1 days, xi1 also sits on its upper bound 1.5 and theta1 on its floor 0.002 (4 of 6 days). The slow factor carries little variance there, and the fit pushes its correlation and vol-of-vol to the bounds. This is a corner that the development-period fits never reached.
  - The wide box is built from development data only, and was not widened after this count, to keep the test period clean.
  - Synthetic markets: 2 of 24 best fits lie outside both boxes. On one of them (2017-01-06) the best fit has rho1 = 0.90. There the network's cost is 9% too high (66.96 against an exact 61.42), while inside the box it is accurate (62.44 against 62.41). The network's only candidate ended 1.6% worse, and the exact starts found the best fit.
- **Synthetic study, diffusion model** (`results/pinn_calib_v3_synthetic/`). It uses 12 design and 12 test days of exact jump-model prices plus noise, so dh is misspecified, as on the real data, and the hyb400x3 and dann400x5 ensembles.
  - Design (`design_dh.csv`): all 12 settings reached the best fit on all 12 design days. The tie rule then picked the fastest: hyb400x3 with 64 starts and 2 polished candidates (`frozen_config_dh.json`).
  - Test (`quality_dh.csv`, `per_day_dh.csv`):
    - accel was within 0.1% of the best fit on all 12 days, so it met the three targets, at 18.6 s per day.
    - exact4_conv was within 0.1% on 11 of 12 days, at 5.9 s per day.
    - exact4_fd reached the same costs (to 1e-7), at 17.7 s per day.
  - The missed day, 2022-04-18: exact4_conv ended 7.9% above the best fit. The network's candidate sat on the box face, and the box guard's exact starts, stepped across the face, reached the best fit, which lies outside the box. The network's own candidates ended 6.6% above it.
  - **The network did not make the difference.**
    - A plain exact fit with 4 Sobol starts, polished to convergence, found the best fit on all 12 test days, at about 7.4 s per day (`multistart_dh.csv`; exploratory, read from the reference stage's runs).
    - The exact recipe's own 4 starts, drawn with the reference stage's seed, also found it on 2022-04-18, so exact4_conv's miss was the luck of its fixed seed.
    - On the design days (from the run's cache, not in git): the exact recipe's 4 starts alone reached the best fit on all 12. 4 Sobol starts missed one design day by 1.6% (2017-01-06, best fit outside the box), and 12 found it.
  - So on synthetic markets the quality comes from the analytic Jacobian and the converged polish, not from the network. The accelerated fit is about 2.5 times slower than a plain exact fit of the same quality; the times come from different stages, so this is rough.
  - Whether the network helps on real quotes is what `bash run_v3.sh calib dh` measures, with `multistart_dh.csv` beside `quality_dh.csv`.
- **Synthetic study, jump model: incomplete.**
  - The run was stopped by the container's 2-hour job limit after the reference and design stages and 7 of the 12 test days. The design tables are written (`design_dhj.csv`, `frozen_config_dhj.json`); the test tables are not. The other numbers below are read from the run's cache, which is not in git.
  - To finish it: `PINNCAL3_SURR=hyb400x3 PINNCAL3_GRID=Q32_p2,Q64_p4 PINNCAL3_NDAYS=12`, then the `test` and `report` stages with `--model dhj --synthetic`.
  - On these markets dhj is the true model. The hyb400x3 network's box excludes most of their diffusion parts: the box guard fired on 11 of 12 design days.
  - Reference: the polish started from the true parameters reached the best fit on all 24 days.
  - Design:
    - Both settings (32 starts with 2 candidates, 64 with 4) reached the best fit on all 12 design days. The frozen choice is hyb400x3 with 32 starts and 2 candidates.
    - The network's own candidates reached it on 10 and 11 of the 12 days, the worst 6.5% above it.
    - The exact recipe's 4 starts alone reached it on all 12.
  - Test, 7 days: accel, exact4_fd and exact4_conv all reached the best fit on every day. accel took 62-80 s per day, exact4_conv 6-17 s.
  - Plain exact multi-start (from the reference stage's runs, all 24 days): 4 Sobol starts reached the best fit on 23 days, with one 6.4% above it. 8 starts reached it on all 24, at about 32 s per day.
  - So, as with the diffusion model: on synthetic markets the exact method with the analytic Jacobian already reaches the best fit, which leaves the network no room to add quality there. With this network the accelerated fit takes about 7 times as long.
