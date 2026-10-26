# Tail-risk rule test: result (14 Oct 2026), run once as pre-registered in `PREREG.md`
**Result: no rule qualifies, so the answer is "no rule" and the baseline stays as it is.**

Selection used development years (2016-2021) only: a rule had to (a) beat the baseline's development mean daily return AND (b) keep its worst development day at or above -200% of premium.
| Rule | Dev mean daily return | Dev worst day | Qualifies? |
|---|---|---|---|
| R0 baseline | -1.72% | -2,774% (19 Sep 2019) | n/a |
| R1 skip days with < 3 trades | -0.18% | -297% | no (worst day below -200%) |
| R2 skip days with < 5 trades | -0.74% | -297% | no (same) |
| R3 drop entry price < Rs 3 | -1.73% | -2,774% | no (mean not higher, 19 Sep 2019 still there) |
| R4 no shorts on days with < 3 trades | -0.01% | -297% | no (worst day below -200%) |
R1, R2 and R4 do remove the 19 Sep 2019 loss (they never trade a day with a single signal) and raise the development mean, but a second single-trade-like day (-297%, 20 Sep 2019) remains, so none meets criterion (b). R3 does nothing to the 2019 day: the exploding option was not cheap by premium (entry Rs 10.95).
**Scoring (baseline only, since nothing was chosen), test years 2022-26:** mean +4.29% a day, Rs 5,000/day total +Rs 2,46,784 (95% interval Rs 1,19,129 to 3,76,919), worst test day -297%, beats random buy/sell (luck mean -2.28%, p < 0.001). Full history 2016-26, fixed Rs 5,000 a day on Rs 1 lakh: final +Rs 2,39,203 but the account dips to -Rs 75,321 (maximum drawdown -152%) because of 2019; by year -6,242 / +8,939 / +25,532 / **-150,312** / -8,225 / +22,728 / +13,413 / +36,598 / +4,614 / +96,880 / +95,279 (2016..2026). The 19 Sep 2019 return is -2,774% of premium.
**Reading rule from the PREREG:** no rule was chosen, so "helps" cannot be claimed for any rule: **does not help / no filter adopted.**
Descriptive, NOT used for selection (columns kept in `selection_development_and_test_columns.csv` for transparency): on the test years R1/R2/R4 would have cut the mean daily return from +4.29% to +1.92% / +0.86% / +1.61% and the worst test day from -297% to -119%. So the simple filters trade away more than half of the test-period edge for the tail protection; this is a hypothesis for future work, not a result to quote as an improvement. Robustness on top-50 was skipped because no rule was chosen (PREREG: it applies to the chosen rule).
Files: `PREREG.md`, `selection_development_and_test_columns.csv`, `test_scoring.csv`, `by_year_rs5000_pnl.csv`, `equity_rs1lakh_tail_rule.png` (baseline curve, full history), `result.json`; script `scripts/exp_tail_rule.py`. Notional stake: no margin, lot sizes, tax or slippage beyond the 2% cost.
