# STATE (resume file) - updated 2026-10-09 ~14:50 IST

## Update 2026-10-09 23:10 IST (user has given 5 days, quality over speed)
* Round 2 done. First finals (chosen.json: ann=R2_A5, dann=R2_D6, pinn_new=R2_P3, pinn_old=lam_pde 0.1 on same arch) running via logs/b2_final.sh -> tables/m1_runs.csv, m2_runs.csv. These stay on record as "first finals".
* Round 3 tuning (logs/round3.py, 21 candidates R3_*, equal effort per family) starts when logs/b2_final.done exists. If any pick changes: write chosen_r3.json, rerun finals under method names suffixed _r3, report BOTH sets. Tuning was uneven in round 2 (dANN got lr 2e-3, PINN never did): say so in the report.
* F1 (ops/fs_queue.sh) and F2 (3 baseline shards, then benchmarks) run concurrently via logs/overnight2.sh; B2 wall times are therefore contended (indicative only).
* After reboot/crash: bash logs/restart_all.sh. Planned extras: 100k-step runs + seed ensemble of the winner, rerun accelerated calibration, wider PINN, larger trading test, verification pass.

## INTERIM M1 read, 2026-10-10 01:45 IST (first finals; 30,000 steps, seeds 0-2; real held-out mean IV error, vol points; M2/M3/M4 and verdict NOT yet written)
* dann 0.0246 +- 0.0011 (best, tight) | pinn_new 0.0474 +- 0.0080 | ann 0.0478 +- 0.0072 | old_ann(ckpt) 0.0494 +- 0.0041 | old_pinn(ckpt) 0.0774 +- 0.0115
* pinn_old (lam_pde 0.1, lr 4e-3 default, tuned 512x4 arch): seed 2 DIVERGED (data loss ~47 at 10k steps, never recovered, real mean 4.44); seeds 0,1 = 0.080, 0.086. Mean 1.54 is dominated by the divergence. Per protocol NO seed is dropped: report mean, SD and the divergence explicitly.
* Reading under the win rule (mean lower AND gap > larger SD): dann beats everything; pinn_new TIES ann (gap 0.0004 << SD); pinn_new beats pinn_old and old_pinn. So the new PINN does NOT beat the strongest ANN (dann) on accuracy M1. Gamma median (M3): pinn_new 0.0120, dann 0.0114, ann 0.0674 (PINN >> plain ANN, ~tie with dANN). Check M3/M4/M2 before concluding.

## FIRST-FINALS VERDICT (report.py run 2026-10-10 02:25 IST; tables in results/pinn2/*.csv, figures in results/pinn2/figures; best ANN on dev = dann)
* M1 vs dann: pinn_new LOSES on real_mean (0.0474 vs 0.0246), p95, max, gamma_med, gamma_p95, res_median; BEATS on res_p95 and res_rms (PDE residual); ties on convexity arb. pinn_old loses nearly everywhere (one diverged seed).
* M2 (5,000 steps, equal compute) vs dann: pinn_new TIES at 100, 300, 1000 labels (accuracy), LOSES at 10,000 (0.139 vs 0.111). pinn_old loses at 100, 1000, 10000.
* So: no accuracy win for the PINN anywhere against the strongest ANN; the PINN's only wins are on the PDE-residual metrics. Round 3/4 may change this; first finals stay on record.

(Note: the phase line below is from before the finals; it is out of date.)

Phase: development tuning only. NO held-out (real chains) scoring has happened. Final comparison not started.

Code: dh2/pinn2/{labels,model2,train2,probe,evalfull,final,report}.py; tests/test_pinn2.py (11 pass); configs/pinn2.yaml. Derivative labels cached in data/cache/pinn2/dlabels_train.npz.

Round 1 (6,000 steps, seed 0, tables/probes.csv; noise ~ +-0.02-0.03):
* ANN best: A_comb (512x4, batch 1024, lr_end 1e-4) 0.149; A_base 0.191.
* dANN: derivative-loss weight hurts as it grows (0.1: 0.26 ... 3: 0.50); best D_l0.003 0.152 (256x5), D_l0.01 0.190; with big arch D_comb2 0.186.
* PINN: old 0.252; kept singles: huber 0.182, rel 0.214, floor1e-3 0.237, curriculum 0.232, iv 0.246; not kept: causal, warm, anneal, wvega, near, sobolev (0.49), lam 0.03/0.3.
  Combos: P_c3 (huber+curriculum, 512x4) 0.121 = best so far; P_c4 (+iv+floor1e-3) 0.140; P_c2 (256x5) 0.146.

Round 2 (12,000 steps, seeds 0,1, tables/probes2.csv): queued (running): R2_A1..A6 (ANN), R2_D1..D6 (dANN), R2_P1..P6 (PINN), 6 candidates each.
Stopping rule: best PINN dev score not improved >2% over the last 8 probes, or 24 h.

Next: after round 2 pick best per family -> write results/pinn2/chosen.json {ann, dann, pinn_old, pinn_new} -> final.py m1ref; m1 ann/dann/pinn_old/pinn_new (30,000 steps, seeds 0-2); m2 all methods x sizes (5,000 steps) -> report.py -> README.md LAST.
pinn_old for final = {"lam_pde": 0.1} on the SAME architecture as the tuned ANN? NO: old PINN = results/pinn settings (256x5) - decided: pinn_old = old recipe on the tuned architecture too (so architecture is not the difference); results/pinn checkpoints are reported separately as 'old_pinn'/'old_ann'.
