# EXPIRY REGIMES (derived from the raw files, 26 Oct 2026)

Method: one raw file per month (the first trading day), list NIFTY option expiries within 14 days of that date and record their weekday. Script kept in the job notes; rerun any time from the raw store. Weekday labels are the data's own; holiday shifts show up as the previous trading day.

| Period | What the files show | Meaning |
|---|---|---|
| Oct 2016 to Feb 2019 | No expiry within 14 days of the sampled day; 14 listed expiries | Monthly (and longer) contracts only |
| Mar 2019 to Aug 2025 | Thursday expiries every week (Wednesday only in months where Thursday was a market holiday, e.g. Mar 2021, Apr 2022, Apr 2024, Apr 2025); 21 listed expiries until Mar 2024, 18 from Apr 2024 | Weekly NIFTY options exist from early 2019; the listed-expiry count drops in 2024 (SEBI weekly-expiry rationalisation) |
| Sep 2025 to now | Tuesday expiries (Monday in Mar 2026 when Tuesday was a holiday); 18 listed expiries | Expiry day moved from Thursday to Tuesday on 1 Sep 2025 (matches published news; the first sampled month is Sep 2025) |

Consequences for the design (to be reflected in features and the bias waterfall):
1. Days-to-expiry structure changes three times (2019, 2024, Sep 2025). Any signal using time to expiry must be checked across these regimes, and the CPCV folds should not mix them blindly.
2. Before March 2019 there are no weekly options, so short-dated (0 to 7 day) behaviour cannot be tested before then.
3. Expiry-day weekday shifts mean "days to expiry" counted in trading days, not calendar days, is the safer feature.

Lot size (decision D11): the history is not settled in the sources I could reach (2024 and 2025 steps are confirmed: 25 to 75 in the Oct 2024 circular, 75 to 65 by circular FAOP70616 of 3 Oct 2025; 2021 and 2023 steps are not confirmed). The backtest therefore uses a constant 65-unit lot for all history. Per-unit returns do not depend on lot size; the real lot is used for live sizing, margin and fixed charges.
