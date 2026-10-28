# Trading test on more contracts per day (pre-registered 14 Oct 2026, before any top-50 result exists)
Question: does the baseline same-close rich/cheap signal keep its sign and size when the contract list per day grows from the 20 most-traded contracts to the 50 most-traded?
Procedure: `python3 scripts/trade_test.py --top 50 --suffix _top50` (same-close) and `--lag 1` (entry one day later); everything else exactly as the shipped top-20 run (thresholds chosen on 2016-2021 only, 2% cost per side, test = 2022 onwards, signal = rich/cheap, plain).
Reported (no choices made after seeing results): mean daily return on the stake, test-period total on a Rs 5,000 daily stake with a 95% bootstrap interval over days (block bootstrap as in scripts/exp_trading_ideas.py), the by-year table 2016-2026 INCLUDING the development years, and the luck benchmark (random buy/sell). 
Reading rule: "holds" = same sign and the same-close test-period interval lower bound above zero; anything else is reported as "does not hold". The top-20 numbers stay the headline unless top-50 is reported alongside them.
Not tested: margin, lot sizes, tax, slippage beyond the 2% cost.
