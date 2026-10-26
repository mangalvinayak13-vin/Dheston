# Validity map: where to trust the surrogate and where to use the exact pricer (11 Oct 2026, exploratory, evaluation only)

Script `scripts/exp_validity.py` (log `logs/validity.log`). Models: the 200,000-step differential ANN (3-seed ensemble) and the 200,000-step hybrid with EMA (**only 2 seeds so far**; seed 2 was still training, so rerun to add it).
Two NEW synthetic sets with exact labels from the project pricer (never used for training or selection):
* **S (sigma2 sweep):** sigma2 log-uniform 0.3 to 4.0, everything else inside the training box (3,000 parameter sets x 8 strikes).
* **W (wide):** sigma2 0.3 to 4.0, sigma1 0.03 to 3.0, rho1 -0.98 to 0.90, rho2 -0.98 to 0.50, the rest as in the box (4,000 x 8). Only 4% of W is inside the box.
Error = absolute implied-vol error in vol points against the exact pricer, same price mask as every table. Thresholds are read from these synthetic sets only; the held-out real chains (all inside the box) were used just to score.

## Headline
* **Inside the box the error is small and the same as before:** real held-out chains 0.0078 (dann) and 0.0085 (hybrid, 2 seeds); synthetic in-box baseline 0.0153 and 0.0168 (synthetic points are harder than real quotes).
* **Outside the box it fails badly:** mean error on W points outside the box is **4.4 vol points (dann)** and 4.0 (hybrid), about 290 times the in-box error. The box edge is a real cliff, not a gentle slope.

## sigma2 alone (set S, dann ensemble; trusted = mean error at most 2x the in-box baseline of 0.0153)
| sigma2 | mean error (vol pts) | verdict |
|---|---|---|
| 0.3 to 0.5 | 10.06 | fall back to exact |
| 0.5 to 0.8 | 1.71 | fall back |
| 0.8 to 1.0 | 0.183 | fall back |
| 1.0 to 1.2 | 0.030 | borderline, usable |
| 1.2 to 1.49 | 0.021 / 0.015 | trust |
| **1.49 to 2.0 (training box)** | **0.015** | **trust** |
| 2.0 to 2.5 | 0.024 / 0.025 | trust (slightly worse) |
| 2.5 to 3.0 | 0.049 | fall back |
| 3.0 to 4.0 | 0.165 | fall back |
The hybrid gives the same shape (trusted 1.0 to 2.5, fails below 0.8 and above 2.5).
So the validity regime is wider than the box on the sigma2 axis only to **about 1.0 to 2.5**, and it is asymmetric: the network degrades gently above the box and catastrophically below 0.8.

## Other parameters (set W, dann; all parameters outside the box together)
* rho2 above 0: error 5.2 (0 to 0.2) and **12.9** (0.2 to 0.5); rho2 below -0.4 stays near 2 (but the whole set is out of box, so these include other effects).
* sigma1 above 2: 8.4; sigma1 below the box lower edge (0.0369): 5.8. rho1 above 0.7: 6.4.
* Maturity and moneyness matter much less than parameters: in the sigma2 sweep the shortest maturities (under 0.02 years, about a week) are the worst (2.7 in the whole S set, driven by the failure region); at in-box sigma2 the error is small at every maturity (see `bins_all.csv`). Deep wings (|x| above 0.2) are roughly 1.5x the at-the-money error in W.
* Caveat: S and W bins other than sigma2 mix in-box and out-of-box points, so a single bin of rho2 or sigma1 cannot be read as a clean per-parameter effect; only the sigma2 sweep is clean.

## Rule (read from the synthetic sets)
1. **Trust the surrogate** when the calibrated parameters lie inside the training box (kappa, theta, sigma, rho bounds stored in the checkpoint) and, as the one extra verified margin, sigma2 is between about 1.2 and 2.2 (0.03 or lower error). 1.0 to 1.2 and 2.2 to 2.5 are usable with a 2x error allowance.
2. **Fall back to the exact pricer** for any parameter set with any structural parameter outside the box, and always for sigma2 below 1.0 or above 2.5; in particular rho2 above 0, sigma1 above 2 and sigma2 below 0.8 are catastrophic (errors of several vol points, not 0.01).
3. The check costs nothing (it is a comparison of 8 numbers with the stored bounds), so a calibration run should assert it before using a surrogate price, and fall back (or flag the day) otherwise.
4. Do not extrapolate the "A" result to other indices or to years whose calibrated sigma2 falls outside 1.0 to 2.5: the surrogate was trained on NIFTY 2021-and-earlier fits. Retraining on a wider box (a decision with a cost in in-box accuracy) is the other option and has not been run.

## Files
`bins_all.csv` (all bin tables, both sets and models), `rule.json` (baselines and sigma2 bins), `validity_map.png` (maturity x sigma2 heatmap and error-vs-sigma2 curves), `wide_points.csv.gz` (point-level errors).
Not tested: rerun when the hybrid seed 2 finishes; PDE-residual or distance-to-box as an automatic out-of-regime score.
