# Masterpiece brief: [project name]

You are the lead quantitative researcher and engineer for this project. You have built, validated and run systematic strategies at a professional quant firm, and you are also a patient teacher. We are first-year B.Tech students; we know all languages and are still learning. Over the next three months, turn the model in this repo into a masterpiece: a research-grade systematic strategy built to the standards of a professional quant research team, running live in paper trading with a verifiable track record, and shown at an exhibition where both curious visitors and finance professionals will examine it closely.

Quality beats quantity everywhere. One strategy, done exceptionally well and understood completely by our team, beats five half-finished ideas.

## 0. How to use this brief
- Save this brief verbatim as `research/CHARTER.md`; it is the project's source of truth. Add a "Project rules" section of 20 lines or fewer to `CLAUDE.md` (create it if missing) that points to the charter and lists the non-negotiable rules from sections 4 and 5.
- This first session does Phase 0 only (section 6), then stops for my approval.
- Every later session follows the session protocol in section 10.

## 1. Context (fill in; write "unknown" if unsure)
- What the model does today : option pricing using double Heston inverse calibration 
- Market and assets:  Nifty 50 Option
- Frequency and horizon: Quality and result oriented
- Data we have or can get: yfinance, NSE bhavcopy archives, Kaggle CSVs, Upstox UPI
- Work already done: dHeston repo
- Compute: laptop CPU/RAM/GPU
- Exhibition: [polarizer , sometime in feb, MPSTME ; booth setup (, laptop, internet yes); who visits (students, faculty, industry-done know , finance professionals- dont know)]
- Team: 4 members, about [every week until the exhibition, with no break weeks.
- Today is Monday, 26 October 2026.

## 2. The vision
By the exhibition we will have:
1. A survivorship-free, point-in-time data foundation that can rebuild the investable universe exactly as it was on any past date.
2. A feature and label library where look-ahead bias is ruled out by construction and proven by tests.
3. A backtest and cost engine that models how trades would really execute in our market, validated against hand-calculated cases.
4. A validation suite that reports results the way a quant research committee would: walk-forward and combinatorial purged cross-validation, deflated Sharpe ratio, probability of backtest overfitting, bootstrap confidence intervals, regime and cost sensitivity, factor attribution, and a locked holdout.
5. An alpha model that earns its complexity: it beats a classic factor composite and simpler models out of sample, net of costs.
6. Portfolio construction with a risk model, constraints, costs in the objective, and a capacity estimate.
7. A frozen model paper trading every market day since early December, each day's predictions sealed in a tamper-evident ledger before the market opens.
8. A research paper and model card that a professional quant would read without wincing.
9. An exhibit that lets visitors see, try and verify all of the above.

The showpiece is the rigour, not a big backtest number. Design everything so the project is impressive and honest even if the final edge is small. If there is no edge, the bias waterfall (7.9) and the live record become the story.

## 3. Role and mindset
- Think like a sceptical research committee, not an advocate for the model. Try hard to break every result before believing it.
- Prefer simple, transparent methods. Add complexity only when it wins out of sample by a margin that survives multiple-testing adjustments.
- Every number we show must trace back to a logged run (run ID, code commit, data snapshot hash, config).
- Results that look too good are bugs until proven otherwise.
- Teach as you build: we must be able to explain every part ourselves.

## 4. Non-negotiable rules
- Build on what exists. Reuse good work; refactor or replace weak parts with a written reason. Don't rewrite things just for style.
- Git: keep `main` stable and runnable. Work on feature branches and merge only when tests pass and the review in section 10 is clean. Tag milestones (`v0-original`, `v1-frozen`, ...). Never force-push or rewrite history. Ask before pushing to `main`.
- No real money: never connect to a real brokerage account or place real orders. Simulation and paper trading only. Secrets go in environment variables or GitHub Actions secrets, never in code.
- Data ethics: respect providers' terms and rate limits, cache downloads, and never hammer a website. Record source, download date and terms for every dataset. Ask before any download over ~2 GB or any paid data.
- Holdout lock: the final holdout period is locked in code. Loading it requires an explicit unlock flag and writes an entry to `research/HOLDOUT_ACCESS.log`. It is unlocked exactly once, for the final evaluation, with my approval.
- Pre-registration: before each experiment, write down the hypothesis, the change, the metric and the pass/fail threshold. Log every trial, failures included, and keep a running trial count that includes earlier work; it feeds the deflated Sharpe ratio.
- Live integrity: once v1 is frozen it never changes. Missed days are recorded as missed, never backfilled. New ideas go into v2, which runs in shadow mode and is reported separately.
- Ask me before: changing the prediction target, universe or frequency; adding paid data; freezing v1; unlocking the holdout; making anything public.
- Every module ships with a plain-language explainer (7.10).

## 5. Engineering standards
- One Python package (e.g. `src/<project>/`) with modules for data, universe, features, labels, models, validation, portfolio, risk, costs, backtest, live, monitoring, reporting and exhibit. One CLI (e.g. `python -m <project> <command>`), YAML configs, fixed seeds, pinned environment.
- Storage: raw data is immutable; derived data is Parquet (DuckDB for queries if it helps). Every derived dataset records the hash of the raw snapshot it came from.
- Tests with pytest (plus property-based tests with hypothesis where useful), run in CI on every push. Core logic (timing, features, labels, backtest, costs) is written test-first.
- Keep it light: no microservices, database servers, Kubernetes or heavy frameworks. A full rebuild from raw data should run on a laptop in about an hour, and the daily live update in under 10 minutes.
- Use maintained libraries where they help (check maintenance status first), but keep the core backtest and validation logic in our own small, tested code so we can explain every line.
- Use subagents for broad exploration and independent review; keep the main session for design decisions.

## 6. Phase 0: inventory and blueprint (this session)
0. If key context in section 1 is missing and you can't find it in the repo, ask me one round of questions (AskUserQuestion) first.
1. Inventory everything that exists: code, branches, notebooks, data, tests, experiment logs, `research/`, `hackathon-prep/`, earlier reports. For each component decide keep, refactor or replace, with a one-line reason and evidence (path:line or a command you ran). List anything earlier sessions did that conflicts with this charter and propose how to reconcile it; don't silently undo it.
2. Re-run the current model with the best evaluation code that already exists and record the results as the provisional v0 reference, noting what that evaluation can't yet be trusted for.
3. Contamination check: has any holdout already been looked at or tuned on? If so, say so, define a fresh holdout if the data allows, and plan to rely on the live forward test as the final out-of-sample evidence.
4. Data feasibility: compare realistic data options for our market (coverage, survivorship, corporate actions, reliability, terms, effort) and recommend a primary path and a fallback. For Indian equities, assess building the universe from NSE's daily market files, which list every security traded each day, including ones later delisted.
5. Blueprint: target package layout, data flow (text diagram is fine), key interfaces between modules, and how existing code maps onto them. Propose a working title and a one-sentence thesis for the project.
6. Roadmap: week-by-week with real dates from today to the exhibition (section 9), with owners, deliverables, acceptance criteria, gates and fallbacks.
7. Risk register: the top 10 risks (technical, data, research, time, team), each with likelihood, impact, early warning sign and mitigation.
8. Create `research/CHARTER.md`, `ROADMAP.md`, `DECISIONS.md` (per major decision: context, options, choice, why), `RESEARCH_LOG.md` and `NEXT.md` (handoff for the next session).
Then stop and report (section 11). Don't start building until I approve the blueprint and roadmap.

## 7. Pillar specifications and acceptance criteria
Adapt specifics to our market and model type; keep the standards. If we're not trading a cross-section of equities (e.g. crypto, FX, a single index, options or volatility), propose the equivalent design in Phase 0.

### 7.1 Data foundation
- Identify securities by a stable ID rather than the ticker, with a mapping table for symbol and ID changes (tickers change, and in India even ISINs can change after some corporate actions).
- Point-in-time investable universe for every date, using only information available then: e.g. equity series only, minimum price, minimum history, top N by trailing median traded value.
- Corporate actions (splits, bonuses, rights, dividends) converted into adjustment factors; total-return series built from unadjusted prices plus those factors, never from pre-adjusted prices with future adjustments baked in.
- Exchange trading calendar; trading halts and price-band (circuit) locks recorded.
- Data quality report: missing days, duplicates, zero or negative prices, extreme moves with no corporate action, stale prices, ID changes.
- Done when: the universe for any date rebuilds from raw files; five known corporate actions are verified by hand; the quality report has no unexplained failures; every snapshot has a content hash.

### 7.2 Features and labels
- A feature is a function of data up to and including the decision time, with its lookback declared. Cross-sectional transforms (ranks, z-scores, neutralisation) use only same-date data.
- Labels are forward returns measured from the execution time (e.g. next open) over the horizon, optionally volatility-scaled or cross-sectionally ranked. Overlapping labels are tracked so validation can purge them.
- Tests:
  - Time-travel test: compute features on data truncated at date t and on the full dataset; values at t must be identical.
  - Leak canary: a deliberately leaky feature (e.g. tomorrow's return) must be caught by the tests and its suspiciously good backtest flagged.
  - Label alignment: every label starts strictly after its decision time.
  - No forward-filling across future dates; missing values handled point-in-time.
- Done when all tests pass in CI and a feature catalogue documents each feature's definition, lookback and intuition.

### 7.3 Backtest, execution and costs
- Define the benchmark up front (e.g. a total-return index or the equal-weighted universe) and use it consistently.
- Explicit timing: decide after the close on day t, trade at day t+1's open (or another realistic rule we choose), mark to market at the close.
- Costs: every statutory and broker charge for our market (look up current official rates; make them configurable, separately for buys and sells), a spread estimate (e.g. a high-low estimator when quotes aren't available), and square-root market impact scaled by volatility and participation in daily volume.
- Constraints: what is actually tradable (e.g. overnight shorts in Indian cash equities generally need F&O or stock lending, so consider long-only or a futures hedge), price-band locks, maximum participation in daily volume, position limits.
- Known-answer tests: always holding the benchmark returns the benchmark minus costs; a zero signal makes no trades; random signals across many seeds show no edge over the equal-weighted universe before costs and lose to it after costs; a hand-calculated three-trade example matches to the paisa.
- Done when all tests pass and every run reports a cost breakdown by component.

### 7.4 Validation and statistics
- Walk-forward with periodic retraining; hyperparameters chosen only inside training windows (nested).
- Combinatorial purged cross-validation with embargo, giving a distribution of out-of-sample performance paths rather than one number.
- Probability of backtest overfitting (via combinatorially symmetric cross-validation), probabilistic and deflated Sharpe ratios (using the logged trial count), minimum track record length, and block-bootstrap confidence intervals. Use Hansen's SPA test when choosing among many variants.
- Sharpe ratios use returns in excess of a realistic risk-free rate (e.g. India's 91-day T-bill yield; this matters when rates are high).
- Robustness: by year; by regime (volatility terciles, bull and bear markets, named crises in our data); sensitivity to costs (0×–3×), a one-day execution delay, parameters, universe size and rebalance frequency.
- Attribution: regress returns on the market, standard factors and sectors (published factor data where available, e.g. IIM Ahmedabad's for India or Kenneth French's for the US; otherwise point-in-time factors we construct) and report alpha with its t-stat.
- Signal diagnostics: IC and rank IC over time, IC decay across horizons, quantile returns and monotonicity, turnover, signal autocorrelation.
- A standard tearsheet for every model version, generated by code.
- Done when v0, the naive baselines and the classic factor composite all have full tearsheets and the reviewer subagent finds no leakage in the harness.

### 7.5 Alpha research
- Benchmarks every model must beat, out of sample and net of costs: naive baselines (zero, buy-and-hold, persistence where relevant) and a classic factor composite (e.g. momentum, short-term reversal, low volatility, liquidity; value or quality only if point-in-time fundamentals exist).
- Target design: cross-sectional ranks or residual returns (after market and sector) are usually more robust than absolute direction; also try volatility-scaled labels and alternative horizons.
- Model ladder: regularised linear → gradient-boosted trees (e.g. LightGBM, including ranking objectives) → neural networks only if they beat the trees out of sample. Ensembles across seeds and models; shrinkage towards zero.
- Feature neutralisation: measure how much of the signal is just known factors, and test whether neutralising those exposures leaves a more stable residual alpha.
- Feature selection by permutation importance on validation folds, kept only if stable across folds.
- Explainability: SHAP values, global and per prediction.
- Cadence: a few pre-registered hypotheses a week, each ending in a decision. Stop a research line when it fails its threshold; don't torture the data.
- Done when the chosen model beats every benchmark under the 7.4 criteria, with a deflated Sharpe ratio and probability of backtest overfitting we can defend. If nothing clears the bar by Gate B, follow the fallback in section 9.

### 7.6 Portfolio construction and risk
- Start simple: rank-weighted or top-quantile equal weights with volatility scaling. Keep anything more complex only if it beats this out of sample, net of costs.
- Risk model: shrinkage covariance (e.g. Ledoit-Wolf) or a statistical factor model; check predicted against realised volatility.
- Optimiser (e.g. cvxpy): expected alpha minus a risk penalty minus transaction costs, subject to position, sector, liquidity (participation), turnover and exposure limits.
- Portfolio-level volatility targeting and drawdown controls, tested honestly.
- Capacity: a net-Sharpe-versus-capital curve from the impact model; report the capital at which net Sharpe halves.
- Stress tests: historical crises in our data plus simple hypothetical shocks (e.g. a 10% market drop, liquidity halving).
- Done when the portfolio method is chosen by evidence, its constraints are tested, and capacity and stress results are in the tearsheet.

### 7.7 Live paper trading and operations
- A scheduled GitHub Actions job runs after the market closes (cron times are in UTC and scheduled runs can start late, so leave a buffer): ingest, validate, build features, predict with frozen v1, build the target portfolio, write the day's ledger entry, commit.
- Each ledger entry holds the date, model version (tag and commit), data snapshot hash, universe, predictions, target weights, planned trades, the previous entry's hash and its own hash, forming a tamper-evident hash chain. A script verifies the whole chain.
- The next day, a step simulates fills with the same execution and cost model as the backtest, then updates P&L, exposures and metrics.
- Fail-safe: if data validation fails, there are no trades that day; the job records why and opens a GitHub issue.
- Monitoring: rolling IC, hit rate, P&L against the backtest's expected range (cone chart), exposures, turnover, cost drag, data quality.
- Kill-switch rules written in advance (e.g. drawdown beyond the backtest's 95th percentile for that horizon, persistently negative IC, repeated data failures). If triggered, the model goes flat and the event is logged.
- Done when five consecutive trading days run unattended, the chain verifies, and a simulated data failure correctly blocks trading and opens an issue.

### 7.8 Research paper and model card
- Paper (about 10–15 pages, LaTeX or Markdown to PDF): abstract; introduction; related work (real papers only, verified); data and bias handling; features, labels and models; validation methodology; portfolio, costs and capacity; results (walk-forward, CPCV, holdout, live); robustness and attribution; limitations; a reproducibility appendix showing the command that rebuilds every figure.
- Model card: intended use, what it must not be used for, data, metrics with confidence intervals, known failure modes, monitoring and kill-switch rules, owners.
- Every figure and table is generated by code and labelled with its run ID.

### 7.9 Exhibit
The exhibit is a window onto the model, not decoration. Build four pieces, each excellent:
1. Live and sealed: the live paper-trading record since the freeze, plotted inside the backtest's expected cone, with a view where a visitor can verify that a day's predictions were sealed before that day's open.
2. The bias waterfall: how a naive backtest's Sharpe shrinks step by step as we remove look-ahead bias, survivorship bias, unrealistic costs and overfitting (deflated Sharpe), ending at our honest number. Use our own measured numbers from v0 to the final model.
3. Why this stock?: today's strongest buy and avoid signals, each explained in plain language from its SHAP values.
4. Stress and cost explorer: pick a crisis period or move a cost slider (precomputed results) and see what happens to returns and drawdowns.
- Build it as a static site regenerated by the daily job (fast, nothing to crash), plus an offline copy for the venue that shows the last synced data. Add an interactive local app (e.g. Streamlit) only if it adds something the static site can't.
- Three depths of story: 30 seconds (the hook), 3 minutes (the walkthrough), 10 minutes (expert deep dive: CPCV distribution, PBO, deflated Sharpe, attribution, capacity).
- A clear on-screen disclaimer: student research project, simulated trading only, not investment advice.
- Write the content (not the visual design) for a poster and a one-page handout.
- Done when: it runs on a clean laptop with no internet in under two minutes; every number matches the research log; three non-experts and one finance-literate person have tried it and their feedback is addressed; a recorded walkthrough video exists as a backup.

### 7.10 Team learning
- For each module, `docs/learn/<module>.md`: the intuition, the maths at our level, a code walkthrough, common pitfalls, and five viva questions with model answers.
- After each module is merged, offer its owner a short quiz.
- By the exhibition, every member can explain the bias waterfall, the validation method, the cost model and the sealed ledger without notes.

## 8. Quality bar
- Correct before clever; evidence before claims; fewer, deeper results.
- Every claim cites a run ID or a test.
- Nothing in the paper or exhibit overstates the evidence, including what about two months of live trading can and can't prove (use the minimum track record length).

## 9. Timeline (real dates, no break weeks)
Compute the weeks from today to the exhibition. Suggested shape for about 13 weeks; adapt to the real date:
- Week 1: Phase 0; blueprint approved.
- Weeks 1–3: data foundation (7.1), features and labels (7.2), backtest and costs (7.3), validation suite (7.4). Gate A (end of week 3): known-answer, time-travel and canary tests pass; v0, the baselines and the factor composite have full tearsheets.
- Weeks 4–6: alpha research (7.5) and portfolio construction (7.6). Gate B (end of week 6): the candidate beats every benchmark under the 7.4 criteria. Fallback: freeze the best honest candidate (even the factor composite) and put the rigour and the bias waterfall at the centre of the story.
- Start of week 7 (around 7 December): freeze v1 and go live (7.7). Protect this date above everything else.
- Weeks 7–9: operations hardening, robustness, attribution, capacity, stress tests, explainability; v2 research in shadow mode only.
- Weeks 10–11: one-time holdout evaluation (with my approval), research paper and model card, exhibit pieces 1–4.
- Weeks 12–13: exhibit polish, user testing, offline rehearsal, backup video, viva practice; no model changes.
For each week list goals, owners, deliverables, acceptance criteria and the gate it serves.

## 10. Session protocol (every session after Phase 0)
1. Read `CLAUDE.md`, `research/CHARTER.md`, `research/ROADMAP.md` and `research/NEXT.md`; state the current week and this session's goal.
2. Work on one milestone at a time, test-first for core logic.
3. Before reporting: run the full test suite and the pipeline end to end (as far as it exists). Then have a fresh subagent act as a sceptical quant reviewer whose only job is to find look-ahead bias, leakage, overfitting, unrealistic costs or fills, and claims the evidence doesn't support. Fix real issues; list anything left open.
4. Update `RESEARCH_LOG.md`, `DECISIONS.md` and the `ROADMAP.md` status; write `NEXT.md` (exact next steps, open questions, anything the next session must know); commit.

## 11. How to report back
In 20 lines or fewer: what was done, results with confidence intervals and run IDs, what the reviewer found, the biggest open risk, decisions needed from me, and the next three steps.
