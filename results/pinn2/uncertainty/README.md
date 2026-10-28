# Model-side sureness checker: does seed disagreement predict the surrogate's error? (11 Oct 2026, exploratory, evaluation only)

Script `scripts/exp_uncertainty.py`. For each method with three trained seeds, uncertainty = standard deviation of the three seeds' implied vols on each scored held-out real quote; error = the 3-seed ensemble's absolute IV error against the exact price.
Nothing is fitted or tuned; the held-out chains are used only to score.

| Method | Ensemble error | Spearman (uncertainty, error) | Error in lowest vs highest uncertainty quartile |
|---|---|---|---|
| plain ANN, 30k | 0.0261 | +0.20 | 0.0207 vs 0.0329 |
| differential ANN, 30k | 0.0158 | +0.16 | 0.0130 vs 0.0198 |
| new PINN, 30k | 0.0297 | +0.18 | 0.0253 vs 0.0381 |
| hybrid, 30k | 0.0246 | +0.20 | 0.0195 vs 0.0300 |
| hybrid, 30k + EMA | 0.0217 | +0.20 | 0.0161 vs 0.0266 |
| differential ANN, 100k | 0.0095 | +0.22 | 0.0075 vs 0.0128 |
| hybrid, 100k | 0.0113 | +0.13 | 0.0099 vs 0.0133 |
| differential ANN, 200k | 0.0078 | +0.15 | 0.0065 vs 0.0094 |

## Reading
* The direction is right for every method: error rises steadily from the least to the most uncertain quartile (the most uncertain quarter is 1.35x to 1.72x as wrong as the least uncertain).
* The strength is WEAK: rank correlations of 0.13 to 0.22. Seed disagreement is a hint, not a reliable detector of bad quotes.
* Gating test (send the most uncertain share of quotes to the exact pricer, which has error 0, keep the ensemble for the rest): for the 200k differential ANN, 20% exact gives mean error 0.0059 versus 0.0078 (a 24% cut); gating 20% of quotes AT RANDOM would cut it by 20%. So the checker beats random gating only marginally (24% versus 20% at a 20% exact share; 6% versus 5% at 5%).
* Practical value: low as a standalone filter. A 3-seed ensemble itself cuts the error far more (differential ANN 200k: single network 0.0115, ensemble 0.0078), so the better use of three trained seeds is as an ensemble, with the spread reported as a rough "how sure" indicator, not as a guarantee.
* Not tested: other uncertainty signals (distance to the training box, the PDE residual of the prediction), and whether the spread transfers to the 2022+ period.

## Version 2: a difficulty predictor (`scripts/exp_uncertainty2.py`, fitted on the DEVELOPMENT set only, scored on the held-out real chains)
A gradient-boosting model (default settings, no tuning) predicts the ensemble's error from the quote's inputs (moneyness, maturity, the 8 model parameters, variance states, price level), with and without the seed disagreement.
| Method | Spearman, seed spread only (v1) | Spearman, inputs only | Spearman, inputs + spread |
|---|---|---|---|
| differential ANN, 30k | +0.16 | **+0.34** | +0.31 |
| hybrid, 30k + EMA | +0.20 | +0.24 | +0.24 |
| differential ANN, 100k | +0.22 | +0.24 | +0.28 |
| differential ANN, 200k | +0.15 | +0.18 | +0.16 |
* Better than seed disagreement alone for the weaker (30k-step) models, but the gain shrinks as the model gets better: for the 200,000-step differential ANN the predictor is barely better than v1 (0.18 vs 0.15).
* Gating (send the predicted-hardest 20% of quotes to the exact pricer): differential ANN 30k, mean error 0.0109 (inputs only) versus 0.0118 (v1) and 0.0127 (random gating); 200k: 0.0057 versus 0.0059 and 0.0062. So the checker beats random gating by about 14% (30k) and 8% (200k) at a 20% exact share.
* Reading: a modest, honest improvement. The best models' remaining errors are small and spread thinly, so they are hard to predict. Use the spread/difficulty score as a rough "how sure" indicator; it is not a guarantee, and the ensemble remains the larger accuracy gain.
