# B2: can a physics-informed network beat the strongest fair data-trained network as a Double Heston pricing surrogate?

Protocol: `PROTOCOL.md` (written before any run; Amendments 1 and 2 are dated and made before the runs they govern). Held-out set = real chains of 2020-12-28 to 2021-12-31 (65,465 scored quotes); the 2022+ test period was never touched.
Win rule: a challenger beats an opponent on a metric if its 3-seed mean is lower AND the gap exceeds the larger seed SD; otherwise tie / loses. Error = implied-vol error in volatility points.

Two sets of finals are on record. **First finals** (round-2 picks; `m1_summary.csv`, `m1_verdict.csv`, `figures/`) and **round-3 finals** (round-3/4 picks; `*_r3.csv`, `figures_r3/`), which are the ones to quote:
round 3 gave every family the same tuning axes (learning rate, width, end rate, batch) because the first round let only the differential ANN use a faster learning rate.

## Full labels (1,000,000 exact prices), 30,000 steps, 3 seeds (round-3 finals)
| Method | Mean IV error | p95 | Gamma error (median) | PDE residual (RMS) |
|---|---|---|---|---|
| ANN (tuned) | 0.0360 ± 0.0021 | 0.099 | 0.0442 | 7.95 |
| **Differential ANN** | **0.0230 ± 0.0013** | **0.062** | 0.0117 | 1.24 |
| PINN (old recipe) | 0.0651 ± 0.0048 | 0.171 | 0.0188 | 0.88 |
| PINN (new) | 0.0370 ± 0.0011 | 0.098 | 0.0121 | 0.74 |
| Hybrid (differential ANN + PDE term) | 0.0314 ± 0.0041 | 0.084 | **0.0084** | **0.58** |

* **New PINN vs the tuned plain ANN:** ties on accuracy; beats it on gamma, PDE residual and convexity-arbitrage rate.
* **New PINN vs the strongest ANN (differential ANN):** loses on accuracy, ties on gamma, beats it on PDE residual, loses on arbitrage rates. **The PINN does not beat the strongest ANN on price accuracy.**
* **Hybrid vs differential ANN:** loses on accuracy (0.0314 vs 0.0230), beats it on gamma (0.0084 vs 0.0117) and PDE residual (0.58 vs 1.24); ties on butterfly arbitrage, loses on strike-monotonicity arbitrage.
* The old PINN recipe is the weakest PINN; its first-finals seed 2 diverged (kept in `m1_runs.csv`, not dropped).

## Few labels, equal compute (5,000 steps, 3 seeds), mean IV error on real held-out chains
| Labelled rows | ANN | Differential ANN | PINN (new) | Hybrid |
|---|---|---|---|---|
| 100 | 1.364 | 0.852 | 0.756 | **0.557** |
| 300 | 0.692 | 0.559 | 0.495 | 0.397 |
| 1,000 | 0.540 | 0.303 | 0.275 | **0.208** |
| 10,000 | 0.133 | 0.113 | 0.123 | 0.098 |

* **The hybrid beats the strongest ANN (differential ANN) at 100 and 1,000 labels** (by about 35% and 31%), and ties it at 300 and 10,000. The new PINN beats the plain tuned ANN at 100 and 1,000 labels and ties the differential ANN at every size.
* So the physics term helps most when labels are scarce, which is the practical point of a PINN.

## Limits, stated plainly
* The hybrid is a fifth method added after the first finals (Amendment 2). It ran the same M1/M2 protocol, but it was not in the original protocol; treat it as an exploratory result that passed the same rule.
* Wall times are NOT comparable: F1 and other jobs shared the CPU while these ran (one small-data run took 1,251 s against about 160 s for its siblings). In the full-label runs the PDE term roughly doubles training time (hybrid 691 s vs differential ANN 318 s, contended).
* Only mean IV error and its 95th percentile are accuracy metrics; the PDE residual and gamma are physics-consistency metrics. The metrics are not independent.
* The held-out period is one calendar year (2021); results in other market regimes are not tested here.
* 3 seeds; the win rule compares means with the larger seed SD, which is strict but not a formal significance test.

Files: `tables/m1_runs.csv`, `tables/m2_runs.csv` (every run), `tables/*_r3.csv` (summaries and verdicts), `figures_r3/bars_r3.png`, `figures_r3/labels_r3.png`, `STATE.md` (log), `chosen.json` (settings).
