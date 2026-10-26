# Cash-reserve rule on Rs 1,00,000 (1151 test days 2022-26): trade the pot, reinvest all profit, touch the reserve only to top the pot back up

| Starting pot | Pot cap (% of equity) | Final total equity | Profit | Final pot | Reserve left | Reserve drawn in total | Largest pot (% of equity) | Max drawdown | Ruin |
|---|---|---|---|---|---|---|---|---|---|
| Rs 5,000 | none | Rs -5,754 | Rs -105,754 | Rs 5,000 | Rs -10,754 | Rs 57,481 | 96% | -80% | 2023-10-25 |
| Rs 10,000 | none | Rs 7,534 | Rs -92,466 | Rs 10,000 | Rs -2,466 | Rs 86,883 | 76% | -92% | 2022-11-21 |
| Rs 5,000 | 25% | Rs 17,552,676 | Rs 17,452,676 | Rs 20,883 | Rs 17,531,793 | Rs 5,661,405 | 25% | -45% | no |
| Rs 10,000 | 25% | Rs 30,973,808 | Rs 30,873,808 | Rs 41,766 | Rs 30,932,043 | Rs 11,149,861 | 25% | -45% | no |
| Rs 5,000 | 10% | Rs 2,054,836 | Rs 1,954,836 | Rs 20,883 | Rs 2,033,953 | Rs 526,957 | 10% | -30% | no |
| Rs 10,000 | 10% | Rs 2,405,244 | Rs 2,305,244 | Rs 41,766 | Rs 2,363,478 | Rs 888,279 | 10% | -36% | no |
| Rs 5,000 | 5% | Rs 636,192 | Rs 536,192 | Rs 20,883 | Rs 615,309 | Rs 332,930 | 5% | -21% | no |
| Rs 10,000 | 5% | Rs 725,694 | Rs 625,694 | Rs 36,285 | Rs 689,409 | Rs 2,833,681 | 5% | -25% | no |

Uncapped, the pot compounds until it is a large share of the equity (or more than the whole account), and the first big losing day ruins the account.
The capped rows are a post-hoc variant: profit above the cap is banked in the reserve. Stake sizes of the uncapped scale are not feasible in practice (margin, lot sizes, market depth).
Descriptive, one pass over the already-reported test days, nothing tuned (the caps shown are all the caps tried).
