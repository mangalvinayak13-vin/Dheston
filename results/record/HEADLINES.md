# Headline numbers (generated Wed 14 Oct 2026 18:28; every value read from the result files)

## Surrogate accuracy: mean implied-vol error on held-out real option chains (vol points; lower is better; 3 seeds unless noted)
| Model | 30,000 steps | 100,000 steps | 200,000 steps | 400,000 steps |
|---|---|---|---|---|
| Differential ANN | 0.0230 +- 0.0013 | 0.0142 +- 0.0005 | 0.0115 +- 0.0005 | 0.0094 +- 0.0004 |
| Hybrid (differential ANN + pricing-equation term) | 0.0314 +- 0.0041 | 0.0162 +- 0.0009 | with averaging (EMA): 0.0114 (seeds so far: 3; same runs without averaging 0.0126) | with averaging (EMA): 0.0085 +- 0.0008 (without averaging 0.0106) |
| Plain tuned ANN | 0.0360 +- 0.0021 | | | 0.0132 (one seed) |
| New PINN | 0.0370 +- 0.0011 | | | |
| Old-recipe PINN | 0.0651 +- 0.0048 | | | |
* Averaging the weights (EMA) helps the hybrid: 30,000 steps 0.0271 +- 0.0020 versus 0.0314 without, same seeds; it does not help the differential ANN (0.0227 versus 0.0230).
* Averaging three seeds' predictions (an ensemble) lowers the 200,000-step differential ANN to 0.0078, and at 400,000 steps to 0.0065 (differential ANN) and 0.0060 (hybrid with EMA).
* At 400,000 steps (seeds 0-2) the hybrid with EMA edges the differential ANN (0.0085 versus 0.0094): the gap is just larger than the larger seed SD, so the pre-registered win rule gives the hybrid a narrow win. Median gamma error of the 3-seed ensembles: hybrid 0.0025, differential ANN 0.0048.
* Physics-consistency (30,000 steps): median gamma error hybrid 0.0084, differential ANN 0.0117, plain ANN 0.0442; pricing-equation residual (RMS) hybrid 0.58, differential ANN 1.24, plain ANN 7.95.
* Scale: the jump model's own fit error to the market is about 1.03 vol points, so a surrogate error of about 0.01 is roughly 1% of the model's own misfit.

## Accelerated calibration (118 paired test days)
* Shipped surrogate: IV RMSE accelerated minus exact 0.0054 (95% interval -0.0091 to 0.0205); wall speed-up 8.0x; exact-pricer calls 11.6x fewer.
* Hybrid surrogate: gap -0.0010 (-0.0141 to 0.0129); speed-up 5.3x; calls 8.0x fewer.
* Against a stronger 32-start exact baseline: accelerated costs 0.90% more objective on average; 96 of 118 days within 1% or better; 94x fewer exact-pricer calls.

## Benchmarks and trading
* Jump model + misfit versus the tuned linear-wing benchmark (1,173 test days): all quotes +0.0004 (a tie); outside the quoted range -0.123 vol points (model better).
* Trading, rich/cheap signal, option only, 2% cost per side: same-close entry 45.9 wins per 100 and +5.7% average return on premium; one-day-delayed entry 46.8 wins per 100 and +6.8%.
* White Reality Check over 8 strategy variants (same-close best variant): p = 0.0056. With a one-day delay no variant has a significant edge.

## Process
* About 151 hours elapsed, 425 neural-network training runs, 12.4 million optimiser steps; tests: 183 passed, 14 deselected, 2 xfailed, 25 warnings in 95.50s (0:01:35).
