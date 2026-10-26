# F1: the 118-day experiments rerun on all 1,174 test-period days (finished 14 Oct 2026, 01:25)
Method, objectives, starts, seeds and budgets are the originals' (see `scripts/fs_common.py`); only the day sample changed (every 10th day -> all days, in a fixed seeded order stratified by year). Per-task READMEs: `daily_fits/`, `pinn_calib/`, `attribution/`, `buckets/`, `crosssection/`, `identifiability/`; every table shows the full sample beside the 118-day sample.

**Headline: every conclusion of the 118-day runs holds on all 1,174 days, and the intervals are 2-3 times narrower.**
| Test | All 1,174 days | 118-day sample |
|---|---|---|
| Same-day IV error, Black-Scholes / single Heston / double Heston / double Heston + jumps (vol pts) | 5.86 / 3.33 / 2.52 / 0.676 | 5.84 / 3.35 / 2.56 / 0.694 |
| Next-day IV error, same four models | 5.88 / 3.47 / 2.71 / 1.094 | 5.97 / 3.59 / 2.84 / 1.142 |
| Cross-section, random 80/20 split by expiry: bs / single Heston / dh / dhj | 5.81 / 3.26 / 2.47 / 0.677 | 5.79 / 3.25 / 2.49 / 0.705 |
| Cross-section, fit on <= 60 days, score on longer: single Heston is as good as the jump model (paired difference +0.04, interval -0.01 to +0.09) | same | same |
| Pooled in-sample IV RMSE over 525,348 quotes: bs / heston / dh / dhj | 6.17 / 3.69 / 2.94 / 0.806 | 6.13 / 3.67 / 2.91 / 0.774 |
| Accelerated calibration (first-round surrogate): fit error exact vs accelerated | 2.521 vs 2.524 | 2.555 vs 2.560 |
| Accelerated calibration wall-clock speed-up / exact-pricer call ratio | 7.8x (7.6-8.0) / 11.5x | 8.0x / 11.6x |
| Identifiability, dhj: median effective rank / days with a parameter near a bound | 11 of 12 / 100% | 11 / 100% |
Attribution waterfall (next-day error, vol pts; steps from the original recipe 4.846 to the final recipe 1.034): the big gains are the IV-space vega-weighted objective (-1.04), global multi-start (-1.07), jumps (-1.59) and carrying yesterday's misfit (-0.17); "clean data" is not significant (-0.03, interval -0.08 to +0.01); the structure/state split with walk-forward costs a little (+0.08, interval +0.07 to +0.10). Same signs and sizes as the 118-day sample.
Honest notes: (1) the speed-up here is for the FIRST-round surrogate; the calibration rerun with the final network (hybrid, 400,000 steps, EMA) is in `results/pinn_calib_hybrid400/` (4.5x wall-clock, 6.9x fewer exact calls, fit error 0.005 vol points lower, interval includes zero); (2) wall-clock times depend on machine load (the call ratio does not); (3) parameters sit within 2% of a bound on about 40% of parameter-days and every day has at least one parameter near a bound: the data do not pin down all ten parameters, which is why the page speaks of fit quality and not of recovered parameter values.
