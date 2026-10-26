# DATA QUALITY (raw NSE NIFTY index-option files, 3 Oct 2016 to 23 Oct 2026)

Produced by `python -m dhq quality` (code `src/dhq/data/quality.py`, 41 dhq tests); full numbers per year in `data_quality.json`. Raw store manifest hash (SHA-256 over per-file hashes): `705b3b9a13e990250c45aa5c8eb9da66ba2fbd45cd3883ba049d186e878c426a`, 2,482 files, 519 MB, identical on two runs. Source: NSE archive files, downloaded 26 Oct 2026 with the repo's own downloaders (`dh2.fetch_nse_old`, `dh2.fetch_nse`), 3 workers, public files, no login; terms are NSE's website terms (not yet read: to do).

## Integrity checks (5,276,317 contract-day rows, 2,482 trading days)
| Check | Count |
|---|---|
| Duplicate (date, contract) rows | 0 |
| Close <= 0 | 0 |
| Traded rows whose close is outside the day's high/low | 0 |
| Contracts listed after their expiry | 0 |
| Days per year (2016 starts Oct) | 61, 248, 246, 244, 250, 247, 248, 245, 246, 248, 199 |

## The important finding: most contract-days did not trade
Rows with traded volume > 0 / all rows: **2016 10.5%, 2017 10.6%, 2018 11.1%, 2019 10.5%, 2020 16.4%, 2021 30.8%, 2022 37.2%, 2023 52.4%, 2024 54.4%, 2025 58.8%, 2026 58.7%** (overall 1,530,457 of 5,276,317 = 29.0%).
A row with zero volume has a settlement-style close and high = low = 0: it is a stale price, not a trade.
Consequences (to carry into the bias waterfall and the design):
1. Any backtest that prices trades on closes without checking volume uses stale prices on about 9 of 10 early-year contract-days.
2. The existing pipeline keeps only out-of-the-money quotes that traded (README); the new engine must refuse fills on zero-volume contract-days (planned test: a signal on a zero-volume day is unfilled with reason "no traded price").
3. The result "edge in early years, none later" could be partly staleness, since early closes are less informative. Measure edge by traded-share bucket.
4. This is the options analogue of survivorship bias: the tradable set changes over time, and the files list contracts that nobody traded.

## Pre-2016 store (backward holdout, decision D13): 2 Jan 2008 to 30 Sep 2016
Downloaded 26 Oct 2026 with `dh2.fetch_nse_old` through a wrapper (`OUT` redirected to `data/nse_index_pre2016`, 3 workers). 2,154 trading days, 244 MB, 129 weekdays skipped as holidays. Manifest hash: `817562fdae7b5c03c8dca847cb662990cddd5609b6f0498f6b7114f2500f002e` (identical on two runs). Per-year numbers: `data_quality_pre2016.json`.
| Year | Days | Share of contract-days that traded |
|---|---|---|
| 2008 | 245 | 20.9% |
| 2009 | 242 | 19.7% |
| 2010 | 251 | 19.4% |
| 2011 | 247 | 12.8% |
| 2012 | 247 | 12.8% |
| 2013 | 247 | 12.0% |
| 2014 | 243 | 11.5% |
| 2015 | 247 | 10.0% |
| 2016 (to Sep) | 185 | 10.6% |
Overall 390,879 of 3,018,846 rows traded (13.0%). Integrity: 0 duplicates, 0 non-positive closes, 0 traded rows outside their high/low.
Explained exception: **100 rows in one file, 28 Nov 2008, for contracts that expired 27 Nov 2008** (volume 709,700 on the first). This is the aftermath of the Mumbai attacks of 26 to 29 Nov 2008 (the 27 Nov file is absent; the expiry fell on a closed day). Those rows are flagged; the engine must not trade 28 Nov 2008.
Two NSE format quirks on real trading days, handled by the wrapper and not by editing repo code: 5 Feb 2008 names the option-type column `OPTIONTYPE` (other days `OPTION_TYP`); 14 May 2012 writes expiry dates with a two-digit year (`31-May-12`). Both days are now in the store.
The pre-2016 data have no weekly options, thinner books and a different cost regime (STT 0.017% on option sales until 31 May 2016, NSE/FATAX/32385; exchange charges before 2016 unverified).

## Not yet checked
Lot sizes by date (several revisions; circular FAOP70616 of 3 Oct 2025 cut NIFTY 75 to 65, earlier changes to be read from NSE circulars), units of the volume column across the Jul 2024 format change (the old file counts contracts, the new one may count units; see the note at the top of `dh2/fetch_nse_old.py`), special sessions and the 2027 holiday calendar, extreme moves between consecutive days, expiry-day regime changes (Thursday weekly until Aug 2025, Tuesday from Sep 2025).
