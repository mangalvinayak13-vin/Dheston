# Where are the surrogates still wrong? (error diagnosis, 11 Oct 2026)

Two breakdowns, deliberately kept apart because of the protocol (choices are made on the DEVELOPMENT set only; the held-out 'real' chains are for reporting):

1. `breakdown.csv`, `by_day*.csv`, `worst1pct_*.csv`, figures (script `analyze.py`): the 65,465 held-out real quotes, seed-0 checkpoints. **Hypotheses only**, because it looks at the held-out set.
   Findings there: errors are thinly spread (worst 1% of quotes carry about 5% of the error; top 5% of days about 12%); higher on days with less-negative correlations and low vol-of-vol, and at longer maturities and in the wings.
2. `breakdown_dev.csv` (script `analyze_dev.py`): the 20,131 scored points of the development 'mix' set, mean over 3 seeds, 30,000-step finals. **This is the one allowed to guide choices.**
   * Mean absolute IV error on this set: differential ANN 0.0332, hybrid 0.0359, plain ANN 0.0425, new PINN 0.0433 (a harder distribution than the real chains: it includes box-sampled extreme parameters).
   * Errors concentrate in extreme regions: wings (x below -0.15: 0.056 to 0.075; x above 0.15: 0.040 to 0.055 versus 0.022 to 0.027 near the money), long maturities (120 to 220 days: 38% of the error), high vol-of-vol (sigma1 above 0.556: about 0.05 to 0.064), very negative rho2 (below -0.65: 0.05 to 0.064) and positive rho1.
   * The ranking of the models is the same in every bucket: the hybrid is worse than the differential ANN by a nearly constant 0.002 to 0.005 everywhere (one tie, in the highest-v2 bucket). There is no regime where a targeted fix for the hybrid is indicated.

## Reading, and what it rules out
* The two sets disagree on where the hot spots are (held-out: less-negative rho, low sigma1; development: extreme sigma1, very negative rho2, wings). A fix aimed at the held-out hot spots would be tuning to the held-out set, so **no targeted resampling or loss weighting is justified**, and none is planned.
* The development hot spots are the rare extremes of the training box; the real chains seldom sit there, so weighting them is unlikely to move the held-out metric.
* What remains justified by the development set: more exact labels (all regions improve together), averaging (EMA, ensembles) and longer training, which are being tested under the registered protocol (Amendment 3, `scripts/exp_ema.py`).
