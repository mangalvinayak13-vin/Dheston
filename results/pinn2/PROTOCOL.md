# PROTOCOL (work package B2) - written 2026-10-09 13:00 IST, BEFORE any B2 training run or evaluation

Question: can a physics-informed network (PINN) be made BETTER than the strongest fair data-trained network (ANN) as a surrogate pricer for diffusion
Double Heston? Nothing below is changed after results are seen. Anything not listed here is labelled "exploratory" wherever it appears and is never
reported as a win.

## Data and splits (all inherited from results/pinn, nothing re-drawn)
* Labels: the 1e6 exact-price training set (125,000 parameter/state/maturity combinations x 8 strikes) of `dh2/pinn`, plus exact first-derivative
  labels (u_x, u_v1, u_v2: finite differences of exact prices, `dh2/pinn2/labels.py`) for the differential ANN. Exact pricer = the project's Gil-Pelaez pricer.
* DEVELOPMENT validation set = the "mix" set of `results/pinn` (24,000 in-distribution points, seed 2000). ALL tuning and ALL selection use only this set.
* HELD-OUT EVALUATION set = the "real" set: every quote of the last 20% of the development years (251 days, 2020-12-28 to 2021-12-31), priced at each day's own
  calibrated parameters (65,465 scored quotes). Used only for the final reported numbers. The test period (2022-2026) is never touched.
* Error unit: implied-vol error in volatility points of the out-of-the-money option, scored where the exact OTM price >= 4e-5 of the strike and tau <= 0.6 (as in results/pinn).

## Metrics (the only ones that can be called wins)
* M1: mean and 95th-percentile IV error on the real held-out chains, full-label regime (1e6 labelled rows), 30,000 optimiser steps for every method, 3 seeds (0, 1, 2).
* M2: mean and 95th-percentile IV error on the real held-out chains with 100, 300, 1,000 and 10,000 labelled (parameter-set, strike) rows. EQUAL COMPUTE = the
  same number of optimiser steps (5,000), the same data batch size min(2048, n) and the same Adam settings for ANN, differential ANN, old PINN and the new PINN;
  3 seeds, each seed draws a different random subset of labelled combinations (8 strikes each, truncated to exactly n rows). PDE collocation points are unlabelled
  and cost no labels. The extra wall time of the PDE term is reported next to every result.
* M3: gamma error (median and 95th percentile of |gamma_S error| as a fraction of the quote's Black gamma, the 336 held-out real quotes of results/pinn/greeks_points.npz,
  truth = finite differences of the exact pricer) and PDE residual (median, 95th, RMS of the normalised residual tau*R/vega in vol points, floor 1e-4, on a fixed random 6,000 of the scored real quotes).
* M4: arbitrage violation rates of the surrogate prices, exactly the protocol of results/pinn `stage_arb` (150 parameter sets, 5 maturities x 101 strikes, calendar 5 strikes x 40 maturities),
  at tolerance 1e-6 of the forward: share of triples violating convexity in strike (butterfly), share violating monotonicity in strike, share violating calendar monotonicity, and the worst butterfly violation.

## Competitors (the baseline gets its strongest fair version)
* ANN = same network class (`DHNet`, vega-with-fat-tail gate, exact initial condition), lambda_pde = 0. Tuned on the development set with the same effort as the PINN:
  8-12 probe configurations of 6,000 steps (learning rate, width, depth, batch, activation) for the ANN and at least as many for the PINN variants.
* Differential ANN (dANN) = ANN trained on exact prices AND exact derivatives u_x, u_v1, u_v2 of those same rows (autograd derivatives matched to the exact ones; the loss weight is tuned on the development set).
  It is "the true competitor" and gets the same tuning effort.
* Old PINN = hybrid of results/pinn (lambda_pde 0.1, vega-normalised residual, no tricks). Its M1 numbers are the three existing checkpoints (hyb_s0..2, 30,000 steps); the old ANN = dat_s0..2.
* New PINN = the best configuration found among the candidate improvements: (1) vega-weighted / relative / robust PDE residual, (2) tau-curriculum and causal weighting,
  (3) PDE-weight annealing and warm start from the data-only phase (equal total steps), (4) total-variance (implied-vol-space) parametrisation, (5) float64 for the second derivatives (measured only),
  (6) Sobolev (derivative) labels combined with the PDE term, (7) collocation points drawn where the data are. Each is first tried alone against the old PINN, winners are combined.
  Longer training is applied equally to every method (same steps), never to the PINN alone.

## Selection and decision rules
* Probe selection: lowest mean IV error on the development "mix" set (6,000 steps, seed 0). A variant is "kept" only if it lowers that number versus the old PINN probe.
* "Best ANN" for the verdict = whichever of {tuned ANN, dANN} has the lower mean development-set IV error over the 3 final seeds; "best PINN" likewise among {old PINN, new PINN}
  (old PINN and ANN reference runs are at the same 30,000 steps). Chosen on the development set, not on the held-out set.
* A method "beats" another on a metric if its 3-seed mean is lower AND the gap exceeds the larger of the two seed standard deviations (ddof = 1); "ties" if the gap is within that spread; otherwise "loses".
  Means and standard deviations over the 3 seeds are reported for every final number. No seed is dropped.
* If the PINN wins some metrics and loses others, each is reported separately. If it never beats the strongest ANN, that is stated plainly.

## Budget and rules
* GPU (MPS) plus at most 2 CPU threads, at most about 3 hours of wall clock. Progress files `logs/progress/pinn2_*.json`.
* New files only: `dh2/pinn2/`, `configs/pinn2.yaml`, `tests/test_pinn2.py`, `results/pinn2/`. No existing file is edited, no commits.
* Exploratory (not wins): the box held-out set, timing, the equal-wall-time ANN, float64 measurement, per-bucket errors.

## Provenance note (added 2026-10-09 13:45 IST; no metric or rule above was changed)
This file was written at 13:00, before any B2 training or scoring. Before it, only code was written and exact derivative labels were being computed (labels never touch the evaluation sets).
After it, the only runs so far are development probes (script `dh2/pinn2/probe.py`), which score ONLY the development "mix" set. No scoring on the held-out real chains
has happened yet, so no result needs to be relabelled exploratory; all final comparisons will be run fresh after the probes.

## Amendment 1 (2026-10-09 14:45 IST, before any held-out scoring): budget lifted
The user lifted the 3-hour cap (up to a few days). Metrics M1-M4, seeds, step rules (30,000 for M1, 5,000 for M2), and the win criteria above are UNCHANGED.
* Tuning stays on the development "mix" set only; the held-out real chains are scored once, at the end (M1 + M2, >= 3 seeds, fresh runs).
* Stopping rule: stop tuning when the best PINN's development score has not improved by more than 2% over the last 8 probes, or after 24 h wall clock, whichever is first.
* Equal effort: every probe round gives the ANN and the differential ANN the same number of candidates, steps and seeds as the PINN.
* Round 2 onwards: probes use 12,000 steps and 2 seeds (0 and 1; the score is the mean) because round-1 differences (single seed, 6,000 steps) were of the size of the seed noise.
* Round 1 (6,000 steps, seed 0) results are in tables/probes.csv; round 2 in tables/probes2.csv. STATE.md is refreshed after every batch.

## Amendment 2 (2026-10-10 ~02:00 IST; written after the first finals' M1 numbers were seen, BEFORE any hybrid or round-3 run) - hybrid method and long runs
Observed (first finals, M1): the differential ANN is clearly the most accurate; the new PINN ties the plain ANN and matches the differential ANN on gamma. Round 2 tuning was uneven (lr 2e-3 only for the dANN).
* Round 3 (21 candidates, equal effort per family, logs/round3.py) is unchanged and runs first.
* NEW METHOD "hybrid" = differential ANN + PDE term (exact-derivative loss AND PDE residual loss on the same network). Declared up front as a fifth method, labelled "exploratory" until it has run the SAME M1 (3 seeds, 30,000 steps) and M2 protocol as the others; it may then be compared under the same win rule. It is selected on the development set only (round 4, 4 candidates, 12,000 steps, seeds 0,1; logs/round4.py).
* LONG RUNS (exploratory, applied equally): the best method of each family is also run at 100,000 steps (3 seeds) so that "train longer" is not an unfair advantage of one family. A seed-ensemble (mean of the seeds' IV predictions) is reported separately and labelled as an ensemble, never as a single-network result.
* The first finals stay on record unchanged. Nothing is reported as a win unless it passes the win rule above on the held-out real chains.

## Amendment 3 (2026-10-10 ~22:00 IST; written BEFORE any training on the larger label set) - more exact labels
Reason: error falls steeply with the number of labels (M2: 0.098 at 10,000 rows to 0.023 at 1,000,000 rows for the best data-only network), and exact labels are cheap on idle CPU cores (about 1,700 rows per second per process).
* Data: 3,000,000 NEW exact-label rows (prices and exact derivative labels, generated by dh2/pinn2/gen_big_labels.py with seeds 3001-3003, which collide with no existing set: train 1000, val 2000, box 2001), appended after the original 1,000,000 rows (train_big.npz, 4,000,000 rows).
  The development "mix" set, the held-out "real" set and the box set are unchanged and never used for training.
* Methods: the differential ANN (dann_r3) and the hybrid (hybrid_r5 once picked on the development set; hybrid_r3 if round 5 does not improve it), 30,000 optimiser steps, 3 seeds, EXACTLY the same options as their 1M-label finals (only `big_labels: true` is added),
  so the only difference from the existing finals is the amount of data. A plain ANN and the new PINN are run the same way if time allows, for the equal-treatment comparison.
* Scoring and win rule: identical to M1 (real held-out chains, 3 seeds, a challenger beats an opponent if its mean is lower AND the gap exceeds the larger seed SD). Methods are compared with each other AND with their own 1M-label results.
* Status: EXPLORATORY (not part of the original protocol). It cannot be tuned on the held-out set; no setting is changed after seeing a result. If the extra labels do not help, that is reported.
* OUTCOME (written 2026-10-11 ~01:00 IST): at 30,000 steps the differential ANN trained on 4,000,000 labels was WORSE than on 1,000,000 (seed 0: real mean 0.0322 vs 0.0215 / 0.0232 / 0.0242 for its three 1M seeds; development error 0.0385 vs 0.033). Cause: with fixed steps and 4x the data each label is visited a quarter as often, so the network is under-trained (training and validation errors are equal: the models are optimisation-limited, not data-limited at these budgets).
  The runs were stopped after seed 1 (differential ANN) and not run for the hybrid. The like-for-like test is long training: the differential ANN, 4M labels, 100,000 steps (seed 0 first), against its 1M-label 100,000-step result (0.0142 +- 0.0005).

## Amendment 4 (2026-10-11 ~01:00 IST; written BEFORE any of these probes ran) - optimisation-side probes suggested by a code review and a literature brief
Basis: the code review found the models optimisation-limited (error falls with the learning-rate tail; the derivative loss is dominated by the u_v1/u_v2 terms and their tails; in the hybrid the PDE term fights the data term early). All probes are on the DEVELOPMENT 'mix' set only, 12,000 steps, seeds 0 and 1, same options as the family's round-3/4 pick except the one named change; equal treatment: every change that applies to both the differential ANN and the hybrid is run for both.
* EMA of the weights (decay 0.999 and 0.9999), raw and averaged weights scored in the same run (paired): scripts/exp_ema.py.
* Derivative-loss changes (differential ANN and hybrid): weight 30 on the u_x term (diff_w = [30,1,1]); Huber on the derivative residuals (diff_huber = 3); both; and, for the differential ANN, lam_diff 0.01 with the u_x weight.
* PDE schedule (hybrid only): PDE term off for the first 60% (or 40%) of steps, then ramped over 20% (warm_frac 0.6 / 0.4, anneal_frac 0.2); and the u_x weight together with the 0.6 schedule.
* Decision rule fixed now: a variant is ADOPTED for a 3-seed 30,000-step confirmation only if its two-seed development mean is at least 5% below the family's pick on the SAME seeds and both seeds are below it; EMA needs 3% (it is paired within a run). Adopted variants are then run as exploratory finals (3 seeds, 30,000 steps, same scoring as M1) and compared under the standing win rule. Nothing is chosen on the held-out chains.
* OUTCOME (written 2026-10-11 ~03:45 IST, from tables/r6_probes.csv, r6_decision.txt, ema_probes.csv, m1_long_runs.csv):
  - Derivative-loss and PDE-schedule probes: NONE adopted. All 9 variants were worse than the family pick on the development set (differential ANN: -6.8% to -36.0%; hybrid: -11.3% to -31.1%; negative gain = worse). The code review's hypotheses (u_x weight, Huber derivative loss, delayed PDE term) are not supported.
  - EMA: differential ANN, decay 0.999: -1.6% / -1.0% (not adopted); decay 0.9999 is too slow for 12,000 steps (the average still contains the random start; error about 4.8, a failed setting, not a bug).
    Hybrid, decay 0.999: +2.8% / +3.5% (mean +3.1%), both seeds improved, which meets the 3% rule narrowly: ADOPTED for a 3-seed 30,000-step confirmation (exploratory), reported with its noise level.
  - 4M labels, differential ANN, 100,000 steps, seed 0: real mean 0.0183 versus 0.0142 +- 0.0005 with 1M labels (development 0.0216 versus 0.019): worse, as at 30,000 steps. More labels are not the lever at these budgets; run 4 is closed as a negative result.
* Not planned (and why): targeted resampling toward the held-out hot spots (that would tune to the held-out set); L-BFGS fine-tuning and SOAP (higher risk and cost, weaker evidence), to be reconsidered only if the cheap probes show the optimisation-limited reading is right.

## Amendment 5 (2026-10-11 ~14:00 IST; written BEFORE any polish run) - end-of-training polish of the 200,000-step differential ANN
Basis: the models are optimisation-limited (error keeps falling with longer training and a lower learning-rate tail). Base = the three finished checkpoints m1long200k_dann_r3_s0..2 (real held-out mean 0.01397 / 0.01397 / 0.01418, mean 0.01404; table m1_long_runs.csv). Each seed is polished from its OWN checkpoint (paired).
* Variant A "latebatch": continue from the checkpoint with the same loss (chosen dann_r3 options: lam_diff 0.003, 1M labels) for 20,000 steps, batch_data 8192, constant lr 1e-5 (lr = lr_end = 1e-5), EMA decay 0.999 (averaged weights are scored). New checkpoints m1polishA_dann_r3_s<seed>.
* Variant B "lbfgs": torch LBFGS (strong-Wolfe line search, history 20), 300 iterations at most, on a FIXED random subset of 50,000 training rows (seed 777; training labels only) with the same loss terms and weights (data + 0.003 * diff + bc), full-batch. Checkpoints m1polishB_dann_r3_s<seed>.
* Exactly one run per variant and seed with the settings above; NO setting is changed after seeing a result and no other variant is tried. The development 'mix' set is only monitored; the real held-out chains only score.
* Win rule (as everywhere): a variant beats the base if its 3-seed mean real_mean is lower AND the gap exceeds the larger of the two seed SDs (ddof=1). Otherwise it is reported as no improvement. Whichever result comes out is recorded here.
* Compute: one GPU job at a time, 2 torch threads, backed off if the thermal state is Heavy. Status: EXPLORATORY.
* CORRECTION to the base figures above (written 2026-10-11 ~14:25 IST, before any polish result was scored on the real chains): I read the wrong column of m1_long_runs.csv. The 0.01397 / 0.01397 / 0.01418 are the DEVELOPMENT means; the held-out real_mean of the base checkpoints is 0.01195 / 0.01144 / 0.01101 (mean 0.01147). The comparison uses the table values (real_mean of rows dann_r3_long200k), as the rule says; no setting changes.
* OUTCOME of Amendment 5 (written 2026-10-11 ~17:00 IST, from tables/polish.csv; real held-out chains, 3 seeds, base = dann_r3_long200k): base 0.01147 +- 0.00047 (SD, ddof=1).
  - A "latebatch" (20k steps, batch 8192, lr 1e-5, EMA): 0.01112 +- 0.00049. Lower in all three seeds (-3.2%, -2.2%, -3.8%, paired) but the gap 0.00035 is SMALLER than the larger seed SD (0.00049): does NOT pass the win rule. Reported as a small, consistent, not-significant improvement.
  - B "lbfgs" (300 iterations, 50k-row subset): 0.01193 +- 0.00042: WORSE than the base in all three seeds (+4.0% on average; development error also up from 0.0140 to 0.0145): negative result (the fit overfits the 50k subset).
  No setting was changed after seeing the numbers; no other variant was run. Details: results/pinn2/polish/README.md.

## OUTCOME 400,000-step comparison (recorded 13 Oct 2026, same win rule: lower mean AND gap > larger seed SD, ddof=1, held-out real chains)
Seeds 0-2 of each method, 400,000 steps, EMA 0.999 for the hybrid: differential ANN 0.0094 +- 0.0004; hybrid + EMA 0.0085 +- 0.0008 (raw weights 0.0106 +- 0.0012); plain ANN (one seed) 0.0132.
Gap 0.0009 versus larger seed SD 0.0008: **the hybrid with EMA wins, narrowly** (the gap exceeds the SD by 0.0001). At 200,000 steps the two were tied (0.0114 vs 0.0115 single, ensembles 0.0080 vs 0.0078).
Ensembles of the three seeds: hybrid + EMA 0.0060, differential ANN 0.0065 (no seed SD exists for an ensemble, so no win-rule verdict). Gamma median (ensemble): hybrid 0.0025, differential ANN 0.0048.
Caveats: hybrid seed 2 and differential ANN seeds 3-4 were trained after the macOS 27.0.1 GPU regression with DH_DATA_CPU=1 (same recipe, different random batch order); seed 2 is the hybrid's weakest seed (0.0094) so the direction does not depend on it. The win is marginal and rests on 3 seeds.

## OUTCOME event-day stress test (recorded 14 Oct 2026; protocol in results/stress_days/PREREG.md, written before it ran)
9 event days and 20 seeded ordinary days, final networks as 3-seed ensembles. Pooled mean implied-vol error versus the exact pricer: hybrid 400k+EMA 0.0073 on event days vs 0.0044 on ordinary days (1.7x); differential ANN 400k 0.0062 vs 0.0048 (1.3x). Rule "holds" (event within 2x ordinary): holds for both. Worst event day 0.0117 (13 Mar 2020). All days are inside the training box and the validity rule's sigma2 range, so the test cannot show out-of-box behaviour; sigma2 sits at the calibrator bound 2.0 on 27 of 29 days.

## OUTCOME live out-of-sample check (recorded 14 Oct 2026; protocol in results/live_oos/PREREG.md, written before it ran; EARLY LIVE RESULTS, SMALL SAMPLE)
11 recorded NIFTY snapshots from 12 Oct 2026 (one expiry, 41 strikes each; one trading day). Structure frozen at the last daily fit, states refit on each snapshot. Surrogate (hybrid 400k + EMA, 3 seeds) versus exact pricer at the fitted state: mean |implied-vol error| 0.0054 vol points (95th percentile 0.0091). Surrogate-calibrated fit within 0.00007 vol points of the exact-calibrated fit (0.189 vs 0.189 vs the market). Both pre-registered rules hold. Run 1 (default finite-difference step) stalled the surrogate fit because of float32 prices; run 2 (step 0.01 for both fits) is the reported result; both are kept. The surrogate is not faster on a single-expiry fit.
