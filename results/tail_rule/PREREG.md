# Pre-registration: tail-risk rule test (written 14 Oct 2026, before any rule was computed)

**Question.** The same-close rich/cheap baseline lost 2,774% of premium on one day (19 Sep 2019: a single short 11,000 call, 10.95 -> 308.3). Does a simple, fixed rule remove that kind of day without giving up the edge?

**Data (read-only).** `data/results/trades_dhj_main_top20.pkl` (same-close, top 20 contracts/day); robustness row: `data/results/trades_dhj_main_top50.pkl`. Signal = `rich_cheap_edge`, plain (unhedged), |edge| >= the `rich_cheap_edge / plain` threshold in the matching `trade_test_*.json`; direction = sign(edge) (sell what the model calls rich, buy cheap); trade net = dir*(p1-p0) - 0.02*(p0+p1) (2% of price per side); daily return on the stake = sum(net)/sum(p0) of that day's kept trades, no kept trade = 0 (exactly `scripts/exp_stake_table.py`). Development = days before 2022-01-01, test = 2022-01-01 onwards.

**Candidate rules (ALL fixed now; nothing is added after seeing results).**
- R0 baseline: keep every signalled trade.
- R1: skip a day if it has fewer than 3 signalled trades.
- R2: skip a day if it has fewer than 5 signalled trades.
- R3: drop trades whose entry price p0 is below Rs 3 (proxy for tiny out-of-the-money options that can explode in a gap).
- R4: on days with fewer than 3 signalled trades, drop the SHORT trades (keep longs); on days with 3 or more keep everything.

**Selection (development years only).** Among R1-R4, a rule qualifies if (a) its development mean daily return is higher than R0's AND (b) its worst single-day return on development is no worse than -200% of premium. Choose the qualifying rule with the highest development mean daily return. If none qualifies the answer is **"no rule"** and that is reported as the result. The test years are not looked at to choose.

**Scoring (once).** For the chosen rule (and R0): test-years mean daily return; Rs 5,000/day total 2022-26 with a 95% stationary-bootstrap interval over days (mean block 10, 5,000 draws, seed fixed, as in `scripts/exp_trading_ideas.py`); worst day; by-year table 2016-2026 including 19 Sep 2019 (what the rule does to it); luck benchmark = random buy/sell with the same kept trades (1,000 draws); Rs 1 lakh equity curve with a fixed Rs 5,000/day stake over 2016-2026 (as `scripts/exp_backtest_curve.py`) and its maximum drawdown. Robustness row: the same chosen rule on top-50, same thresholds, no re-selection.

**Reading rule.** "Helps" = test-years mean daily return not lower than baseline minus 0.5 percentage points AND the full-history maximum drawdown of the Rs 1 lakh fixed-stake curve is smaller than the baseline's. Anything else = "does not help". No public-site or headline changes follow from this test.

**Not modelled.** Margin, lot sizes, tax, slippage beyond the 2% cost. Rule choice is on one dataset; a rule that helps here is a hypothesis, not a proven filter.
