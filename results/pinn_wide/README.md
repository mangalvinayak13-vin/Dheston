# The wide-box surrogate

**Status: domain built and code tested; the networks have NOT been trained yet.** 3 seeds × 400k steps is about 7-9 GPU hours per seed on the project's Mac.
Run `bash run_v3.sh wide-labels`, then `wide-probe`, then `wide-train`, then `wide-eval`. The pre-registered protocol is `PROTOCOL.md`.

## Why

The surrogates of results/pinn and results/pinn2 share one box, built from the diffusion model's development-period fits. That box cannot serve the
jump model (the headline model) or long expiries:

| Fitted days inside the box (`tables/coverage.csv`) | old box (results/pinn, results/pinn2) | wide box (this folder) |
|---|---|---|
| jump model, development period (1,256 days) | 12.8% | **100%** |
| jump model, test period (1,174 days; not used to build the box) | 28.3% | **99.1%** |
| diffusion model, development period (1,256 days) | 100% | 100% |

- The jump model's fast factor has a much lower vol-of-vol than the diffusion model's: median 0.86, against the old box's [1.486, 2.0]. Outside the old box, the 400k networks err by 5.4-6.0 vol points on average, and by 18-23 at low sigma2 (results/pinn2/validity400).
- In the jump-model fits, dk = kappa2 - kappa1 sits on its upper bound (15) on 14% of days.

## Box (`domain.json`)

| | kappa1 | theta1 | sigma1 | rho1 | kappa2 | theta2 | sigma2 | rho2 | tau (years) | abs ln(F/K) |
|---|---|---|---|---|---|---|---|---|---|---|
| old box | 0.05-4 | 0.002-0.25 | 0.037-1.5 | -0.98 to 0.457 | 0.25-19 | 0.002-0.109 | **1.486-2.0** | -0.98 to -0.154 | 1 day-0.6 | 0.30 |
| wide box | 0.05-4 | 0.002-0.25 | 0.037-1.5 | -0.98 to 0.457 | 0.25-19 | 0.002-0.119 | **0.090-2.0** | -0.98 to -0.072 | 1 day-**2.0** | **1.0** |

- The labels reach |ln F/K| = 1. The jump mixing (`dh2/pinn2/jumpmix.py`) evaluates the network away from the money, where the jump density puts mass; the quotes themselves stay within 0.22.
- The derivative labels are exact (`dh2.pricegrad.normalized_call_and_grads`); results/pinn2 used finite differences. They are checked against central differences in `tests/test_pinn_wide.py`.
