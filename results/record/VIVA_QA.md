# Viva sheet: likely examiner questions and honest, verified answers (generated Wed 14 Oct 2026 18:28 from the result files)

Numbers refresh when `scripts/make_viva.py` is re-run on the freeze day. Answers say plainly where a result is a limit.

**1. What did you build?**
A pipeline that prices options with the Double Heston model (two independent variance factors), fits it to real NSE option chains, and uses neural networks as fast stand-ins ("surrogates") for the slow exact pricer, so calibration is much cheaper. Everything is tested against the exact pricer.

**2. Why two variance factors?**
One factor cannot fit short- and long-dated smiles at once; two factors (fast and slow) can. The cost is that more parameters are harder to pin down from one day of prices (see question 9).

**3. How accurate are the networks?**
On real held-out chains the 400,000-step differential ANN has mean implied-vol error 0.0094 vol points (0.0065 as a 3-seed ensemble); the hybrid with weight averaging is slightly better, 0.0085 (0.0060 as an ensemble), a narrow win by the pre-registered rule. At 200,000 steps the two were tied (0.0115 and 0.0114). For scale, the jump model's own misfit to the market is about 1.03 vol points, so the surrogate error is around 1% of that.

**4. Does a physics-informed network (PINN) beat an ordinary network?**
Not on plain price accuracy, once the ordinary network is tuned fairly: at 30,000 steps the new PINN scores 0.0370 versus 0.0360 for a tuned plain ANN (a tie) and 0.0230 for the differential ANN. Where physics helps is gamma and the pricing-equation residual, and when labelled data is scarce (the hybrid beats the best data-only network at 100 and 1,000 labels in the few-label test). I report this rather than a headline win.

**5. What is the hybrid and why use it?**
A differential ANN (trained on exact prices and exact price sensitivities) with the pricing-equation penalty added. At 30,000 steps its gamma error is 0.0084 versus 0.0117, and its equation residual 0.58 versus 1.24; weight averaging then lifts its accuracy (0.0271 versus 0.0314).

**6. How do you know you did not overfit or leak test data?**
Settings were chosen on a development set only; the held-out real chains were scored once per fixed protocol written before the runs (`results/pinn2/PROTOCOL.md`, with dated amendments). Seeds are never dropped, a win needs a gap larger than the seed spread, and experiments that failed are reported as failures (4 million labels, derivative-loss changes, a PDE warm-up schedule).

**7. How much faster is the accelerated calibration, and what does it cost in accuracy?**
Versus a strong 32-start exact baseline: 94x fewer exact-pricer calls, at 0.90% higher objective on average (96 of 118 days within 1% or better). Wall-clock speed-ups were measured under load, so the call ratio is the clean figure. With the hybrid surrogate the gap is smaller but the speed-up is 5.3x instead of 8.0x.

**8. Does it make money?**
Not reliably. With the rich/cheap signal at 2% cost per side, entering at the same close as the signal gives 45.9 wins per 100 and +5.7% average return on premium, and it survives a data-snooping test (p = 0.0056). Entering one day later gives 46.8 per 100 and +6.8%, with no significant edge. I think part of the same-close edge may be a closing-price artefact (a hypothesis, not proven), and we only have daily closes, no bid-ask. The edge also failed in 2016 to 2021 before costs.

**9. Are the ten parameters identified?**
No. The daily starting variance level is pinned down; the mean-reversion speeds are not (equally good fits give very different speeds). That is consistent with the calibrated second-factor vol-of-vol sitting at its upper bound on nearly every day (all 8 sets I inspected, and 75% or more of the training parameter sets), and it is stated as a limit, not hidden.

**10. What are the limits?**
(a) The surrogates were trained and validated in the calibrated regime (second-factor vol-of-vol between about 1.5 and 2.0), not for arbitrary parameters. (b) Held-out accuracy is for one calendar year (2021). (c) Only closing prices, no intraday or bid-ask data. (d) The trading result is about mispricing signals, not a deployable strategy. (e) Three seeds per result (eight for some).

**11. What went wrong, and what did you learn?**
Several ideas failed under the pre-registered rules: 4 million labels (the networks are limited by training steps, not data), derivative-loss weighting, a delayed PDE term, and a hedging simulation whose first version was invalid because the simulated states left the training region. The lesson that held up: for these networks, longer training, weight averaging and ensembling are what move the error.

**12. How much work is behind it?**
About 151 hours elapsed, 425 training runs and 12.4 million optimiser steps, 183 passed, 14 deselected, 2 xfailed, 25 warnings in 95.50s (0:01:35) in the test suite, plus independent verification of the results.

**13. What would you do next?**
Widen the training region and test other years; add intraday and bid-ask data (recording live option chains has started); test the horizon-matched and memory-based trading signals under the same pre-registered rules.
