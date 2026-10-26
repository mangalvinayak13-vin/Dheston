# Pre-registration 2: three trading ideas (written 11 Oct 2026 ~14:00 IST, BEFORE any of these variants was run)

Data: `data/results/trades_dhj_main_top20.pkl` (same close) and `..._lag1.pkl` (entry one day later); thresholds from the matching `trade_test_*.json`.
Columns used: day, p0 (entry price), p1 (exit price, one day later), dF, dFwd, forecast_edge (pattern-memory forecast minus market, vol points), rich_cheap_edge (model value minus market, vol points), T_days.
Development = days before 2022-01-01. Test = 2022-01-01 onwards (1,139 days), scored ONCE. Nothing is changed after the test is seen.

## Common rules
* Trade = long if edge > 0, short if edge < 0, held one day. Net = sign x (p1 - p0) - 2% x (p0 + p1) (cost 2% per side). Option only (no hedge leg).
* Daily return on the stake = sum(net) / sum(p0) of that day's signalled trades; no signalled trade = 0.
* Baseline B = existing best variant: rich_cheap_edge, option only, |edge| >= plain threshold from the json (same file/entry rule as the variant).
* Rs 1 lakh table: fixed stake 5% of Rs 1,00,000 = Rs 5,000 per trading day, no compounding, per calendar year 2022-2026 and total; 95% interval = bootstrap resampling days (2,000 draws).

## The three ideas
1. **Horizon-matched signal (H).** Holding is one day, so only near-dated mispricings should close fast. Same signal and threshold as B, plus T_days <= Tmax. Tmax chosen on development ONLY from {15, 30, 60} by highest development mean daily return (B itself = no cap is not eligible). 
2. **Memory agreement (M).** Trade only when sign(forecast_edge) == sign(rich_cheap_edge), |rich_cheap_edge| >= its plain threshold AND |forecast_edge| >= its plain threshold; direction = the common sign. No tuned parameter.
3. **Noise filter (N).** Same signal and threshold as B, plus entry price p0 >= Pmin rupees (tiny premiums make the percentage return noise). Pmin chosen on development ONLY from {2, 5, 10, 20} by highest development mean daily return.

## Success rule (all three must hold on the TEST period, same-close entry, which is the primary result)
 (a) variant mean daily return > baseline B's mean daily return;
 (b) the paired difference (variant minus B, daily) has a stationary-bootstrap (5,000 draws, mean block 10 days) lower confidence bound > 0 at the 98.3% level (one-sided 95% with Bonferroni for 3 ideas);
 (c) beats the luck benchmark: p < 0.05 against random trades (same number of trades per day drawn at random from that day's whole top-20 pool, random direction, 1,000 repetitions).
If (a) holds but not (b)/(c) the idea is reported as "no proven gain". The next-day-entry results are reported for information; an idea is NOT called tradable unless its next-day mean is also > 0 with (c) holding.
Negative results are reported in full and none of the three is dropped. Number of looks counted: 3 ideas + baseline.
