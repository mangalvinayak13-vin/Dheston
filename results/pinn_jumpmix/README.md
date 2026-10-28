# Merton mixing check

`dh2/pinn2/jumpmix.py` turns the diffusion surrogate into a jump-model pricer without a new network (DECISIONS.md decision 14).
`exp_jumpmix_check.py` checks it on every fitted jump-model day (`outputs/parameters_dhj_main.csv`, 2,430 days), with 15 strikes |ln K/F| <= 0.22 (the data filter).
The error is |implied vol of the mixed price - implied vol of the exact price| in vol points, on out-of-the-money prices of at least Rs 1 on a 25,000 strike (the data filter).
Files: `summary.csv` (by part, price floor and maturity) and `per_day.csv` (each day's worst quote per part).

## Part A: the mixing alone

The exact diffusion pricer is plugged into the mixing and compared with the exact jump-model price. Both sides use the same independent COS pricer (`dh2/cos.py`), so the difference is the mixing's own error: Poisson truncation, the correction grid and the cubic interpolation.

- All 2,430 days, 9 maturities from 3 days to 2 years, 295,255 quotes: mean 2.8e-8, 99th percentile 4.5e-7, worst 7.6e-6 vol points (a 2-year expiry).
- Down to Rs 0.05 (327,657 quotes) the worst quote is the same.
- Every price inverted to an implied vol.
- The plan's acceptance bound (within 1e-3 vol points on all 2,430 days) is met, with the worst quote 130 times inside it.

## Part B: the network through the mixing

This part uses the 3-seed 400k hybrid ensemble of results/pinn2, on the 493 days (20.3%) whose diffusion part lies inside its box, at maturities up to its 0.6-year limit (45,970 quotes).

| maturity (days) | 3 | 7 | 14 | 30 | 60 | 120 | 210 | all |
|---|---|---|---|---|---|---|---|---|
| mean error (vol points) | 0.0037 | 0.0036 | 0.0048 | 0.0063 | 0.0068 | 0.0089 | 0.0173 | 0.0078 |
| 99th percentile | 0.022 | 0.025 | 0.030 | 0.037 | 0.036 | 0.046 | 0.098 | 0.056 |
| worst | 0.079 | 0.160 | 0.198 | 0.146 | 0.109 | 0.076 | 0.172 | 0.198 |

- On a third of these days the worst quote errs by more than 0.05 vol points, and on 5.9% by more than 0.1.
- The worst days are 23-30 April 2020 (0.14-0.20) and 10-12 July 2024 (0.13-0.15).
- The error is the network's own diffusion error, not the mixing's. On 9 days checked (the 6 worst, 2024-07-10, and 2 typical ones), the network with the jumps switched off erred as much or more at the same parameters. On 2020-04-29 the worst was 0.24 without the jumps, against 0.20 with them. This was an exploratory spot check, not part of the script.
- For comparison, this ensemble's error on real held-out 2021 chains is 0.0060 vol points (results/pinn2).
- The other 79.7% of jump-model days lie outside this box. The wide-box ensemble (results/pinn_wide) is built to cover them, and `bash run_v3.sh wide-eval` reruns this part with it (`--ckpts ... --tag wide`).

In the calibration (results/pinn_calib_v3), the network only proposes starting points, and every candidate is polished with the exact pricer. So a network error can cost a missed basin, but it cannot make the final fit wrong.
