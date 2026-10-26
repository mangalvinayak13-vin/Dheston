# RISK REGISTER (top 10)

| # | Risk | Likelihood | Impact | Early warning | Mitigation |
|---|---|---|---|---|---|
| 1 | The signal has no edge after a one-day delay (the repo already points this way) | High | High for a "beats the market" story; low for the rigour story | Gate A tearsheet: delayed-entry net Sharpe CI includes 0 | Pre-agreed: composite goes live, claim "no edge", bias waterfall and sealed ledger are the story |
| 2 | Leakage in the new harness (timing, forwards, rate smoothing) | Med | Very high | Canary not caught; too-good CPCV | Time-travel and canary tests first; independent reviewer; a teammate who did not build it checks |
| 3 | Cost model wrong (STT/charges/margin/lot size/impact) | Med | High | Hand-calculated three-trade test off by a paisa; live vs backtest parity gap | Dated rates from official pages; known-answer tests; Friday parity check |
| 4 | Data path breaks (NSE blocks, schema change, missing days) | Med | High | `fetch` errors/429; manifest hash differs on rebuild | Backoff and caching; fallback Upstox; fail-safe "no trade + issue"; offline snapshot for the exhibit |
| 5 | Holdout contamination (no clean data exists) | Certain | Med | n/a | Declared up front; holdout weakly contaminated; live record is the real out-of-sample evidence |
| 6 | Multiple-testing: too many looks (N already large) | High | High | DSR < 0.95 with N >= 50 | Pre-registration; hard cap of 5 hypotheses per sprint; DSR uses the full count |
| 7 | Time: 13 weeks plus 1, gates are tight, go-live Mon 14 Dec | High | High | Gate A not met by Sun 22 Nov | Slip rules; cut list order; protect go-live; strategies 2 and 3 are first to drop |
| 8 | Live job reliability (GitHub Actions late/failed, NSE file posted late) | Med | Med | Missing ledger entries in staging week | Buffer in cron; record missed days honestly; manual run procedure; five unattended staging days |
| 9 | Team knowledge gap (AI-assisted code the team cannot explain; one-author history) | High | High | Explain-back sessions stumble | Saturday explain-backs; docs/learn/ with viva questions; each person owns one role; viva bank 40+ questions |
| 11 | The v0 trading numbers and the model walk-forward are not reproducible bit-for-bit (found 26 Oct: forecast within 0.005 vol points, trading counts differ 3x) | Certain | High (Gate A needs identical hashes; old numbers cannot be quoted) | `research/v0_rebuild/REPRODUCTION.md` | Determinism audit (seed every random draw, fix chunk order, compare two runs); re-score v0 through the new engine; label old tables "not reproduced" |
| 10 | Exhibition day: Sun 1 Feb may be Budget day or a special session; venue Wi-Fi/laptop failure | Med | Med | NSE calendar for 2027 lists a session or holiday | Check calendar by 15 Jan; offline copy and backup video; booth runbook |
