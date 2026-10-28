# PROTOCOL: the wide-box surrogate, written 2026-10-28, BEFORE any wide-box training run

Question: can the surrogate be trained on a box that covers the jump model's diffusion part and long maturities without losing the in-box accuracy that
results/pinn2 reached? Settings: configs/pinn3.yaml. Code: dh2/pinn2/wide.py, dh2/pinn2/final_wide.py, dh2/pinn2/train2.py (labels_npz, lam_sens).

## Domain (development period only)
* The union of the development-period diffusion fits (results/pinn/domain.json) and the development-period jump-model fits' diffusion parts
  (outputs/parameters_dhj_main.csv before 2022-01-01), x1.25 / +-0.05 margins, clipped to the calibrator's bounds; tau 1 day to 2 years; labels to |ln F/K| = 1.
* Coverage measured before training (results/pinn_wide/tables/coverage.csv): jump-model days inside the box, old box -> wide box: development 12.8% -> 100%,
  test 28.3% -> 99.1% (the test-period fits were not used to build the box).

## Labels
* 1,000,000 rows (seed 5000) sampled as dh2.pinn.data.make_dataset, exact prices from the project pricer and EXACT derivatives (dh2.pricegrad.normalized_call_and_grads):
  u_x, u_v1, u_v2 and the 8 structural sensitivities. Validation 24,000 rows (seed 6000); held-out development parameters 24,000 rows (seed 6007).

## The one ablation (decided on the development validation set only)
* lam_sens 0 vs 0.003, 30,000 steps, seed 0. The variant with the lower mean IV error on the validation set is used for the final runs
  (results/pinn_wide/tables/probe_choice.json is written by hand from probe_sens.csv, citing this rule). A tie (within 2%) keeps lam_sens = 0.

## Final runs
* Recipe results/pinn2/chosen.json `hybrid_r3`, 400,000 steps, EMA 0.999, seeds 0, 1, 2; used as a 3-seed ensemble.

## Acceptance (pass / fail, reported either way)
* Mean IV error on the 2021 real held-out chains <= 1.25 x 0.0060 (the current 400k hybrid ensemble).
* results/pinn2 validity set W, points inside the new box: mean <= 0.03 vol points.
* exp_jumpmix_check.py part B with the wide ensemble on every development jump-model day: mean <= 0.03 vol points.
* If any target fails: one retry at width 768 (results/pinn2's plain-ANN width); if it still fails, the wide box is reported as failed and v3 runs
  with the 400k ensembles and the box guard only.
