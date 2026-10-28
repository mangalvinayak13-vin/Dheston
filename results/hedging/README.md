# Delta-hedging simulation: RETIRED, no result to quote (11 Oct 2026)

**First run (this folder): invalid for the networks.** It simulated paths from 8 calibrated real-chain parameter sets. All have the second factor's vol-of-vol at its bound (sigma2 = 2.0) and fast
mean reversion, so the simulated variance fell below the networks' training floor (v < 0.0016) in about 80% of (path, step) states (59% of states were clipped overall), and the finite-difference
"exact" delta was unreliable at these parameters (it hedged worse than the networks at the in-the-money strike). The near-identical numbers across methods say nothing.

**Repair attempt: not possible within the training box.** A screen for moderate-vol-of-vol parameter sets found NONE in the development set: in the surrogates' training box the second factor's
vol-of-vol is between about 1.5 and 2.0 for essentially every parameter set (5th to 95th percentile 1.53 to 2.0, median 1.86), and its mean reversion is mostly fast (median 5.9, 95th percentile 16).
The box was built around the calibrated NIFTY parameters, which cluster at that bound.

**What this means for the model (a limit to state plainly):** the surrogates are trained for, and only validated in, the calibrated regime (strong second-factor vol-of-vol, fast second-factor reversion).
They are not general-purpose Double Heston pricers over arbitrary parameters. The practical hedging question is answered instead by the delta and gamma accuracy against the exact pricer
(`results/pinn2/README.md`, Greeks columns), where the networks are scored on held-out real-chain points.

The script (`scripts/exp_hedging.py`) is kept for the record; its parameter screen currently returns no sets.
