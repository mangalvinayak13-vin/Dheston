# PINN-integrated calibration v3: quality first

**Status: code, tests and protocol are done; the real-data study has NOT been run yet.** It needs the NSE data cache and the walk-forward fits,
which are not in git, and, for the jump model, the wide-box surrogate (results/pinn_wide). Run it with `bash run_v3.sh calib dh` and
`bash run_v3.sh calib dhj`. Nothing in this folder may be quoted as a real-data result until `headline_<model>.json` exists.
The pre-registered protocol is `PROTOCOL.md`.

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
- **Synthetic study** (`--synthetic`: jump-model markets, so dh is misspecified as on the real data): results are written to `results/pinn_calib_v3_synthetic/` when run.
