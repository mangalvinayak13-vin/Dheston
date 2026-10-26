# Trading test on more contracts per day (top 50 vs top 20), run 14 Oct 2026 under PREREG.md
Same signal (rich/cheap, plain), threshold 1.0 vol point (chosen on 2016-2021), 2% cost per side, Rs 5,000 a day stake, test = 2022 onwards, bootstrap over days (block 10, 3,000 draws).
| Entry | Contracts | Test mean daily return | Test total (Rs, 95% interval) | Development mean daily return |
|---|---|---|---|---|
| Same close | top 20 | +4.29% | 2,46,784 (1,19,116 to 3,74,670) | -1.72% |
| Same close | top 50 | +4.99% | 2,92,426 (1,68,019 to 4,25,983) | -1.69% |
| Next day | top 20 | +1.29% | 58,990 (-95,718 to 2,19,649) | -0.75% |
| Next day | top 50 | +1.11% | 64,851 (-87,366 to 2,12,430) | -0.85% |
Reading (rule from PREREG.md): same-close "holds" with 50 contracts (same sign, interval lower bound above zero, slightly larger and tighter than top 20); next-day does not hold (interval includes zero), as before. The development years are negative in every row (the 19 Sep 2019 single-trade loss drives it). Top 20 stays the headline; top 50 is reported alongside it. Notional stake: no margin, lot sizes, tax or slippage beyond the 2% cost.
