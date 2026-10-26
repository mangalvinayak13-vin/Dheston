# v0 rebuild from the full raw data (26 Oct 2026): does the stored v0 reproduce?

Run: `python -m dh2.run_all --config configs/nifty_w6.yaml --stages walk_dhj,forecasts_dhj` (config = `configs/nifty.yaml` with workers 6; nothing else changed), raw store hash `705b3b9a…426a`, 2,482 days (the stored results used data to 6 Oct 2026, so the rebuilt test period has 1,185 days against the stored 1,173). Elapsed: surfaces 48.7 s, walk-forward 65.7 min (6 workers), forecasts 45 s. Logs: `walk_dhj.log`. Adds 0 trials (a reproduction).

## Forecast: reproduces closely, not bit-for-bit
Next-day implied-vol error, vol points, same first 1,173 test days:
| | Rebuilt | Stored | Difference |
|---|---|---|---|
| time-scaled smile (no model) | 1.2356 | 1.2356 | 0 |
| jump model | 1.2022 | 1.2009 | +0.0013 |
| jump model + misfit | 1.0338 | 1.0336 | +0.0002 |
| dev years: jump / jump + misfit | 1.7289 / 1.3172 | 1.7338 / 1.3167 | -0.0049 / +0.0005 |
On all 1,185 days to 22 Oct 2026: time-scaled smile 1.2331; jump + misfit 1.0318. Paired difference vs the time-scaled smile on the 1,185 days: -0.201 [-0.225, -0.180] (stored: -0.202 [-0.227, -0.181]).
**Reading:** the headline forecast result is robust to a rebuild (differences <= 0.005 vol points), but the rebuild is not identical to the stored one. (First reading, corrected below: I suspected nondeterminism; the audit shows the fit is deterministic and the difference comes from chunk boundaries moving when the data grew.)

## Determinism audit (26 Oct, `determinism.py`, 30-day slice of 2022, three runs of about 7.4 min each)
- Same slice, same seed, run twice: maximum |difference| in the structural parameter `eta` = **0.0**. The fit is deterministic.
- Chunk start shifted by 5 days (same seed): median maximum |difference in eta| = **0.89**, up to 1.33 over the 25 common days. The fitted parameters depend strongly on where the chunk (and its 40-day burn-in) starts, while the fitted surfaces and forecasts barely move. This matches the repo's own finding that individual parameters are not identified.
- Cause of the rebuild differences: `run_walk.py` splits the series into 12 chunks with `np.array_split(first..len(S))`, so adding 12 days of data moved every chunk boundary; each chunk has its own cold start and seed (7 + j). It is boundary dependence, not randomness.
- Fix for Gate A (planned, not yet done): define chunk boundaries by fixed dates (not by series length) in the new live/backtest pipeline, so a rebuild on the same data gives identical hashes, and report the sensitivity of the forecast metric to the boundaries as a robustness result.

## Trading tests: do NOT reproduce
`trading_tests` stage (`trade_test.py --top 5`, config `trading.top: 5`), test years, plain (unhedged) option:
| | Rebuilt | Stored (`data/results/trade_test_dhj_main.json`) |
|---|---|---|
| rich/cheap, same close, 0% cost: trades / Rs per trade | 1,400 / +5.16 | 4,168 / +2.69 |
| rich/cheap, same close, 1% cost | +3.02 | +0.71 |
| forecast edge, same close, 0% cost | 1,446 / +4.76 | 1,370 / +6.39 |
| rich/cheap, next-day entry, 0% cost | 899 / +3.36 | 838 / +4.61 |
| forecast edge, next-day entry, 0% cost | 901 / +4.20 | 845 / +6.04 |
The sign pattern matches (positive at 0% cost, shrinking with cost), but the numbers do not: rich/cheap trade count differs by a factor of three, and in the lag-1 and hedged files the development-chosen threshold differs (0 in the stored files, 1 vol point in the rebuilt ones). The README's remark that the trading re-run came out byte-identical does not hold on this machine and data. Candidate causes, not yet separated: (1) the 12 extra days and a different walk (nondeterminism); (2) a fragile development-set threshold choice that flips with tiny forecast changes; (3) the stored top-5 file having been produced with different arguments than the pipeline stage.
**Consequence:** the old trading tables are not a trustworthy v0 reference. v0 will be re-scored through the new engine (entry at t+1 close, no fills on zero-volume days, verified costs) and the old tables are labelled "not reproduced" in the bias waterfall. The rebuilt JSON files are kept here as `*.rebuilt.json`; the stored files in the repo were restored unchanged.
