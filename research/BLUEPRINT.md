# BLUEPRINT: Sealed Smile (working title)

## Target layout (new code only; legacy untouched)
```
src/dhq/
  data/        ingest.py (NSE old+UDiFF -> immutable hashed raw store), calendar.py, contracts.py (contract ID, lot-size and expiry-regime tables), quality.py
  universe/    chain.py (point-in-time tradable chain per date: price, volume, OI, T bands)
  features/    base.py (declared lookback), surface.py (wraps dh2 fit state/misfit), composite.py (model-free signals)
  labels/      forward.py (entry t+1 close, exit horizon h; overlap tracking)
  models/      baselines.py, composite.py, linear.py, gbm.py (later)
  validation/  walkforward.py, cpcv.py, stats.py (PSR, DSR, PBO, MinTRL, bootstrap), tearsheet.py, tests_canary.py
  portfolio/   weights.py (rank weights + vol target), optimiser.py (optional)
  risk/        margin.py, covariance.py, killswitch.py
  costs/       charges.py (STT, exchange, SEBI, stamp, GST, broker; dated rates), impact.py
  backtest/    engine.py (explicit timing), ledgerless fills shared with live
  live/        daily.py, ledger.py (hash chain), verify.py, issue.py
  monitoring/  cone.py, ic.py
  reporting/   numbers.py (registry), figures.py, paper/
  exhibit/     site/ (static), offline/
configs/dhq/*.yaml   tests/dhq/   research/   docs/learn/
```
CLI: `python -m dhq {ingest,build-chain,features,backtest,validate,tearsheet,live,verify-ledger,exhibit,audit}`.

## Data flow
```
NSE files --ingest--> raw store (immutable, SHA-256 per file + manifest hash)
   --chain--> point-in-time chain (per date, Parquet, records manifest hash)
   --dh2 fit (frozen v1 model)--> surface state + misfit (per date, versioned)
   --features/labels--> table keyed (date, contract), lookback declared
   --models--> signal --portfolio--> target positions (margin-aware)
   --backtest engine / live fills (same code)--> P&L + cost breakdown
   --validation--> tearsheet + numbers registry (run ID, commit, data hash, config)
   --live: ledger entry (hash chain) sealed before open--> exhibit (static site)
```

## Key interfaces
- `Chain(date) -> DataFrame[contract_id, strike, expiry, type, lot, close, volume, oi, ...]` uses only data up to `date`.
- `Feature.compute(chain_history, date) -> Series`; `lookback` attribute; time-travel test runs every feature at truncated and full data.
- `Label.forward(chain_history, date, h) -> Series` starting strictly after `date`.
- `Signal` = float per contract; `Portfolio.target(signal, state) -> positions`.
- `Engine.run(positions_by_date, costs) -> fills, pnl, cost_breakdown`; the same `Engine.fill(...)` is called by live.
- `Ledger.append(entry) -> hash`; `verify()` walks the chain.

## Mapping from existing code
| Existing | New role |
|---|---|
| `dh2/data.py`, `fetch_nse*.py` | `dhq.data` wraps them first, replaces pieces only with a written reason |
| `dh2/calib.py`, `struct.py`, `models.py`, `pricer/` | frozen model inside `dhq.features.surface` (no retuning for trading) |
| `hybrids.py` forecasts | features: carry, carry+misfit |
| `trade_test.py` signals | v0 reference signals (rich/cheap, forecast edge) |
| `dh2/stats.py` | start of `validation.stats` (bootstrap); DSR/PBO/CPCV are new |
| `dh2/run_all.py`, `report.py` | reference for the stage/skip pattern; the new registry is separate |
| `tests/` | stays; new tests under `tests/dhq/` |

## Honest design notes
- Index options have no survivorship in the usual sense; the equivalent biases are never-traded or stale quotes, expiry/lot-size regime changes, and closing-print artefacts. The bias waterfall step 3 measures these explicitly.
- Returns are reported on **margin**, not premium, and with the real charge stack; the old "Rs 5,000/day" tables are not reused as headlines.
- If the signal does not survive a one-day delay, v1 = the composite and the claim is "no edge", with the waterfall and the ledger as the story.
