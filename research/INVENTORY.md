# INVENTORY (Phase 0, 26 Oct 2026)

Evidence tags: [Ran] I ran it this session; [Read] read from files. Repo: Dheston, main @ 9b25270 plus PR #3 (branch `worktree-hackathon-prep-audit`, tests 171 passed / 14 skipped / 2 xfailed, CI green).

## Components: keep / refactor / replace
| Component | Where | Decision | Reason and evidence |
|---|---|---|---|
| Surface builder (forwards by put-call parity, implied rate, IVs) | `dh2/data.py` | **Keep, wrap** | Causal rate smoothing is documented (`dh2/data.py:219`); will get time-travel tests added, not rewritten |
| Pricer (Double Heston) | `pricer/models.py` (unchanged copy) | **Keep as is** | Cross-checked against COS/Lewis/MC to 1.5e-6 vol points for options >= Rs 0.05 (`results/pricer_validation/errors.csv`) [Read]; author of origin file "to be confirmed" |
| Independent pricers | `dh2/cos.py`, `lewis.py`, `mc.py` | **Keep** | Used as test oracles |
| Calibration (IV-space, multi-start, jumps) | `dh2/calib.py`, `struct.py`, `models.py` | **Keep, freeze** | The model is the asset; do not retune for trading |
| Forecast variants and benchmarks | `hybrids.py`, `exp_benchmarks_strong.py`, `exp_wing_benchmark.py` | **Keep** | Source of the honest benchmark ladder (tie vs tuned linear wing) |
| Pattern memory | `dh2/memory.py` | **Keep, deprioritise** | Adds nothing as a forecast correction (README finding) |
| PINN/ANN surrogate and accelerated calibration | `dh2/pinn*`, `calib_pinn.py` | **Keep, off the critical path** | 8x faster calibration is useful for the daily live job; not needed for alpha |
| Trading experiments | `trade_test.py`, `trade_robust.py`, `trade_matched.py`, `exp_*` | **Replace by the new engine; keep as v0 reference** | Cost = a flat % of option price per side (`trade_test.py:38`), no lot sizes, no STT structure, no margin; signal-day-close entry is a closing-print artefact (own finding) |
| Trial and pre-registration files | `results/*/PREREG*.md` | **Keep; consolidate into one trial log** | 6 PREREG files exist [Ran: find]; earlier thresholds not all logged (Reality Check README says so) |
| Tests | `tests/` (7 files) | **Keep; add leakage/timing tests** | No time-travel, canary or label-alignment tests exist [Ran: grep "leak\|time-travel" in tests] |
| `pytest` + CI | PR #3 | **Keep** | green on Ubuntu |
| Reports/figures | `results/`, 34 figures | **Keep as v0 evidence** | Not part of the new numbers registry yet |
| Website and Upstox live code | `research_and_website/website/`, `src/upstox_data_fetcher.py` | **Keep, out of scope** | Tokens come from env vars; no real orders (`website/api/live.py:77`) |
| 74 root scripts | repo root | **Leave (your decision: tidy dropped)** | New code goes into a separate package, so nothing is moved |
| Notebooks and `research_and_website/` | 792 MB | **Leave** | Earlier project |
| `hackathon-prep/` | git-excluded folder | **Keep, superseded where it conflicts** | See conflicts |

## v0 reference (provisional) [Ran / Read]
Forecast of the next-day IV surface, 1,173 test days 2022 to Oct 2026 (`python -m dh2.demo`, [Ran]): jump model + misfit 1.034 [0.915, 1.171]; time-scaled smile 1.236; tuned linear wing 1.0332 (tie, +0.0004 [-0.0071, +0.0065]).
Trading, test years (`results/tables/trading_summary.md`, [Read]): signal-day-close entry, 0% cost: +Rs 2.69/trade for rich/cheap plain [+0.22, +5.45] on 4,168 trades; **one-day-delayed entry, 1% cost: hedged rows -2.04 and -2.02 Rs/trade, significantly negative**; plain rows are noisy and include zero.
White's Reality Check (`results/trading_reality_check/README.md`): best same-close variant p = 0.0056 over 8 variants; with a one-day delay the best variant falls to +1.04% per day on premium with no significant edge and the others are negative.
**What this evaluation cannot be trusted for:** (1) closing-print entry (not executable); (2) cost = flat percent, not a real NIFTY charge stack; (3) returns on premium stake with an optimistic margin assumption; (4) thresholds tuned on 2016 to 2021 but the 2022+ test was looked at for many variants; (5) the cached walk-forward pickles are not in git and the local data folder is gone, so the full pipeline was not re-run: only the stored tables, the demo and the 79-day `--quick` window were re-run [Ran: quick exit 0, 9.4 min].

## Contamination check
- Everything from 2022-01-01 to 2026-10 has been scored repeatedly for the model forecast and for at least 12 trading-strategy variants (8 Reality Check + 4 round 2), plus sureness quartiles, tail rule, reserve rule, cost sensitivity, stress days and live OOS. **That period is contaminated for strategy selection.**
- No data is untouched. Proposal: holdout = 1 Apr 2026 to freeze date, labelled "weakly contaminated" (aggregate results through Oct 2026 were seen, no per-trade tuning on that slice was found in the logs I read; not exhaustively audited). The live record from 14 Dec is the only clean evidence and the final out-of-sample claim rests on it.

## Conflicts with earlier sessions and how to reconcile (nothing was undone)
1. Charter wants `src/<project>/`; you dropped the root-script tidy. **Reconcile:** create the new package `src/dhq/` beside the old code and import `dh2`/`pricer` from it; move nothing.
2. Charter section 5/10 asks for subagents; your note from 10 Oct says ask before spawning. **Reconcile:** I do Phase 0 inline; I will ask before the first reviewer subagent (needed at Gate A).
3. Your rule "no Claude co-author trailers" vs the default attribution: **follow your rule**.
4. Hackathon-prep decisions (deck, backup video, mock panels, rehearsals cancelled; no LICENSE; repo public). The charter requires a recorded video, rehearsals and user testing. **Reconcile:** the charter supersedes the cancellation for the exhibition; tell me if that is wrong. Public repo: the ledger and numbers registry will be public; secrets are not in the repo.
5. Public-site rules (never call it 2.0, lead with strengths, caveats in Limits) vs the charter's "bias waterfall as showpiece". **Reconcile:** the exhibit and site use the project's strengths first and the waterfall as the honest-process story; both can be true; confirm.
6. Earlier claim "trading edge survives" was never made; the repo says "not shown to survive a one-day delay". The charter's Gate B criterion 6 will test exactly that.
7. The README says "Implemented with AI assistance (Claude), directed and reviewed by the project owner": keep, and the viva bank must prove the team understands every part.
