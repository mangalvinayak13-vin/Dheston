# End-of-training polish of the 200,000-step differential ANN (11 Oct 2026, exploratory; pre-registered as Amendment 5 in PROTOCOL.md before running)

Each of the three 200k seeds was polished from its own checkpoint. Scored on the held-out real chains (script `dh2/pinn2/polish.py`, table `results/pinn2/tables/polish.csv`, checkpoints `m1polishA_dann_r3_s*.pt`, `m1polishB_dann_r3_s*.pt`; originals untouched).

| Variant | real mean IV error (vol points), seeds 0/1/2 | mean +- SD | vs base | Win rule |
|---|---|---|---|---|
| Base: dANN 200k | 0.01195 / 0.01144 / 0.01101 | 0.01147 +- 0.00047 | | |
| A: 20k more steps, batch 8192, lr 1e-5, EMA 0.999 | 0.01157 / 0.01119 / 0.01060 | 0.01112 +- 0.00049 | -3.0% (all 3 seeds lower: -3.2 / -2.2 / -3.8%) | NOT passed: gap 0.00035 < SD 0.00049 |
| B: L-BFGS, 300 iterations, 50k-row subset | 0.01241 / 0.01160 / 0.01178 | 0.01193 +- 0.00042 | +4.0% (worse in all 3 seeds) | Worse |

* A is a small, consistent gain (paired, same seeds) that is within seed noise by the pre-registered rule; it costs about 0.5-1 GPU-hour per seed. It may be quoted only as "a further 3% reduction, within noise", not as a win.
* B is negative: L-BFGS on a small label subset over-fits it (development error also rose, 0.0140 to 0.0145); the full 1M-row set would not fit in one full-batch step.
* Baseline correction: the first draft of the pre-registration quoted the development means by mistake; the correction was written into PROTOCOL.md before any polish result was scored.
