1. Objective
Does W04 dual-momentum ETF allocation give a statistically and economically meaningful
improvement, after costs, over W06-lab, W17 (vol-targeted trend), equal weight, 60/40
(SPY/IEF), a simple 12-month trend rule and SPY buy-and-hold? Hypothesis not assumed true;
negative/INCONCLUSIVE acceptable; never optimize for the best-looking backtest. Independent of
MUSE and every other system.

2. Absolute restrictions
1 No QuantJourney API (no api.quantjourney.cloud calls, credentials, adapters, hosted
data/backtests/dashboards, connectivity tests). 2 No market data dated after 2020-12-31
downloaded, stored, inspected or ingested before explicit owner authorization. 3 Never edit
config/holdout_manifest.txt; hash mismatch with Appendix A = stop. 4 No change to
preregistration, grid, costs, thresholds, streams or statistical methods after G0 without a
written owner-approved amendment. 5 Never open QuantJourney result pages, any
docs/strategy-results folder, or published performance for W04/W06/W17. 6 No MUSE access; ALRM
V3 only via the source-only export (section 3). 7 No spending, paid services, credentials or
entitlements. 8 Contact only hosts in config/allowed_hosts.yaml. 9 No trading, brokers,
deployment, scheduled jobs or recurring collection. 10 Never commit secrets.

3. Sources and network
QuantJourney Python code only: github.com/QuantJourneyOrg/quantjourney-bt (incl. /strategies)
and github.com/QuantJourneyOrg/qj-api-examples. An implementation resource, not an authority on
validity. Sparse-checkout excluding docs/strategy-results, or delete that folder right after
cloning without listing or opening it. For each reused component record: source file and
function/class, original behaviour, dependencies, unchanged/modified, known defects,
verification; plus repo URL, commit hash, original file SHA-256, Apache 2.0 attribution
(docs/SOURCE_ATTRIBUTION.md). Keep original and modified code separate.
ALRM V3 reuse (read-only, code only): optional export at external/alrm_v3_source_export/. If
absent, log in BLOCKERS.md and skip the audit (never wait). If present, inspect for patterns
only (data acquisition, timestamp normalization, validation, stale/missing detection, logging,
audit trails, snapshots, health checks); never import its models, signals, thresholds or trading
logic; no runtime dependency; implement independently with attribution; write a reuse report.
Allowed hosts: github.com, pypi.org, files.pythonhosted.org, the approved data provider(s)
per SETTINGS, the approved T-bill source. Validate redirects and package-download destinations.

4. Periods, holdout, permissions
Warm-up from 2006-01-01 (lookbacks only). Development 2007-01-01 to 2020-12-31; evaluation
starts when every instrument and the cash proxy have a full 12-month lookback (about mid-2008
with BIL under O2). Sealed holdout 2021-01-01 to 2025-12-31. 2026-01-01 to freeze date:
unassigned, never ingested, never evidence. Forward shadow: first scheduled decision after the
owner-approved freeze, not before 2026-11-02.
Enforcement (build and test BEFORE any data call): DEV_END=2020-12-31; reject requests ending
later. If a provider returns later rows, discard them in memory before any write, log, print or
cache; record only the count and request ID. Any path that persists or logs such a row fails
the build. Tests: mocked provider returning later rows yields zero persisted rows and zero
logged values; a scan fails if any development dataset holds a later date. Two separate flags
in config/holdout_unlock.yaml, both false until the owner sets them: HOLDOUT_UNLOCKED,
FORWARD_SHADOW_ENABLED; the agent may not set either; holdout adapter rejects dates after
2025-12-31; forward adapter rejects holdout dates.
Create config/holdout_manifest.txt per Appendix A and verify its SHA-256 with a real command.
The holdout is SEMI-BLIND (owner has seen 2021-2025; QuantJourney publishes overlapping
results); forward evidence is primary. Holdout use: one frozen run, only after G2 and
HOLDOUT_UNLOCKED; no retuning/repair/reselection; any later change = new study, new holdout.

5. Universe, cash, data
Risky (9): SPY QQQ IWM EFA EEM TLT IEF GLD DBC. Cash proxy per SETTINGS. BIL starts ~mid-2007;
SGOV supplementary only, never sets the common window. O2: with no verified earlier cash
series, start no earlier than BIL's first valid date plus 12 months; report the shortened
window; never silently shorten a lookback.
Phase 0: provider assessment memo, NO data calls (candidates, coverage, adjustment method,
distributions, rate limits, licensing/permitted use, cost). Free sources only, one primary
provider. O1 second provider (if approved): compare overlapping daily adjusted returns, flag
>10 bps, investigate >50 bps, never merge vendors; if unresolved, single-source and label
SINGLE-SOURCE-UNVERIFIED.
Before using any instrument check: first valid date, coverage, splits, distributions, symbol
changes, missing sessions, adjustment method; produce a first-valid-date table. Use consistently
dividend-adjusted closes for signals and returns; never mix adjusted prices with moving
averages of unadjusted prices. Disclose: adjusted history is revised retroactively; the
universe is chosen with hindsight; inception dates differ; history is short.

6. Data pipeline
Provider > raw > validation > normalization > immutable Parquet > manifests > strategy input >
backtest > ledger. Daily only. Adapter: auth if needed, pagination, retries, rate limits, error
handling, date-range validation, logging with no post-DEV_END values. Checks: missing NYSE
sessions, duplicates, invalid OHLC, zero/negative prices, daily moves >15% flagged, stale
prices, symbol consistency, corporate actions, adjustment method. Never auto-delete flagged
rows; record reason and disposition. Normalize to NYSE session dates, one return convention,
one missing-data policy (a missing price makes the instrument ineligible that day; never
substitute zero or invented values). Storage: data/raw immutable, processed, manifests,
snapshots; never overwrite a dataset used by a completed experiment (new version + hash).
Provenance per dataset: provider, retrieval time, instrument, requested/actual range,
granularity, price-field definition, adjustment method, calendar, missing-data treatment,
validation results, SHA-256.

7. Engine and verification
Default: transparent local engine. Assess QuantJourney's engine once; if it cannot run locally
and pass every test below, build a local one; reuse strategy logic/metrics only after tests;
document the decision.
Timing (fixed): signal uses data through the close of decision day D; trade executes at the D+1
close; returns accrue from the D+1 close; costs charged at execution on traded notional.
Monthly decisions: last trading day of each month; quarterly: last trading day of Mar/Jun/Sep/
Dec. No leverage.
Tests (keep all): A timestamp enforcement (feature stamped after decision date rejected). B
future-data perturbation (changing data after D leaves signals/weights at D identical). C
leakage positive control (future-referencing feature detected and rejected). D valid control
(properly lagged signal passes). E engine-level control (peeking signal: position at D from the
sign of the D-to-D+1 return; no systematic edge under the declared convention, large artificial
edge under deliberately altered same-close execution; record both; a large edge under the
declared convention fails the engine). Timing/accounting tests: signal vs execution date,
weights-to-returns timing, rebalance dates, cash, missing data, cost application. Independent
accounting harness (hand-checkable 3-asset portfolio plus one real basket) matches the engine
within 1e-6 on daily returns, target/executed weights, turnover, costs, cumulative return. No
strategy research until critical engine failures are repaired.

8. Strategies (identical data, calendars, timing, costs; baselines/controls on both monthly and
quarterly calendars; each W04 config compared on its own calendar)
W04: momentum = trailing total return over N months (3, 6, 9, 12) from month-end observations;
eligible only if it exceeds the cash proxy's return over the same window; rank eligible, take
top k (2 or 3); ties: longer horizon, then alphabetical; each slot 1/k; unfilled slots to cash.
Composite (robustness): average of the 3/6/9/12-month returns; eligible if it exceeds the cash
proxy's average over the same four windows.
W06-original (defect check, development window only): inspect source; test whether it compares
adjusted close with a moving average of unadjusted close; report original vs corrected
behaviour, differences, risk-on share; never silently repair and call it a reproduction.
W06-lab (baseline): SPY adjusted close vs its 200-day SMA on the same adjusted series. Risk-on:
equal weight SPY QQQ IWM EFA EEM GLD DBC. Otherwise 50% IEF, 50% cash proxy. Separate from
W06-original.
W17 (baseline): inspect source; take trend rule and volatility lookback from it; 10% annualized
volatility target, 100% exposure cap, remainder cash. Record the exact spec in the
preregistration before any W17 run. 8% and 12% targets are descriptive only.
Controls: equal weight 1/9 each; 60/40 (60% SPY, 40% IEF), quarterly primary; simple 12-month
trend (each risky ETF has a 1/9 slot held if its 12-month return exceeds cash, else cash),
quarterly primary; SPY buy-and-hold. Monthly 60/40 and trend reported separately.

9. Grid and budget
16 primary W04 configs (4 horizons x top-2/3 x monthly/quarterly). 4 robustness configs
(composite x top-2/3 x monthly/quarterly). 4 reserved slots need a written amendment. Hard
maximum 24. Unique ID per config; any output-altering change = new ID. Append-only
experiments/preregistration/trial_registry.csv; no unrecorded runs. Controls and cost
sensitivity are not candidates.

10. Costs
config/research_settings.yaml; strategy files cannot override. All-in cost per side per ETF
trade: base 5 bps; sensitivity 2, 5, 10, 20 bps. Identical for candidate and comparators. No
promotion on a zero-cost result.

11. Statistics
Walk-forward (nested; selecting the configuration is the learned step): 60-month initial
training, 12-month test folds, 12-month step, 1-month embargo; rolling-60 and anchored
variants. Per fold select the highest net Sharpe on training data only, freeze, record OOS
returns. Report stitched OOS stream, both variants, and best full-sample config separately.
Verify the selection logic. A performance slice is not refitting.
Deflated Sharpe with N = registered trial count (<=24); also N=50 and 100. Holm-Bonferroni
across the five primary comparators, one-sided, 5% family-wise. Paired stationary bootstrap:
10,000 resamples, mean block 3 months, seed 20261101, 95% intervals; sensitivity at 6 and 12
months; report the implementation. Robustness: leave-one-instrument-out, drop best calendar
year, all cost levels, full 16-config surface, anchored and rolling, monthly and quarterly; show
poor configs.

12. Streams and gates
Stream S: stitched OOS returns, ~2012-2020 (~9 years; intervals wide; say so in every report);
comparators scored on identical dates. Stream F: the configuration the selection rule picks on
the whole development sample (the candidate to freeze). Report both for every gate.
Gates, all required (S decides 1-6, F decides 7-8): 1 >= +1.0 pp annualized net return vs equal
weight. 2 >= +0.5 pp vs W06-lab and vs W17. 3 positive net difference vs 60/40 and vs 12-month
trend. 4 max drawdown no more than 2 pp worse than the strongest relevant control (highest net
Sharpe, same window). 5 positive net benefit at 10 bps. 6 Holm-adjusted significance at 5%. 7
Deflated Sharpe confidence >= 95%. 8 vs equal weight: positive when each instrument is removed
in turn and after dropping the best calendar year; and at least half of the other 15 primary
configs (all 16 if composite) beat equal weight net of 5 bps. If a test cannot be computed,
report the limitation; never silently substitute another.
Outcome labels (holdout, Phase 5+; include the mapping in the G2 package): VALIDATED FOR
FURTHER FORWARD TESTING (all dev gates passed, holdout point estimates meet gates 1-5, lower
95% bound of net return vs equal weight above zero); PROMISING BUT INSUFFICIENT EVIDENCE (dev
gates passed, holdout favourable, interval includes zero or thresholds unmet; the highest label
in those cases); NO MEANINGFUL IMPROVEMENT (dev gates passed, holdout not favourable); REJECTED
(dev gates failed); INCONCLUSIVE (data/engine problems). Favourable = positive point estimate
vs all five primary comparators. Never call a result validated if any gate was missed.

13. Diagnostic D-1 (non-gating; no extra configs; cannot change the label)
M = SR_a - rho*SR_p (excess returns over the cash proxy). For S and F: candidate vs equal weight
and vs 60/40: both Sharpes, rho, M with paired-bootstrap 95% intervals; 90/10 and 80/20 monthly
blends vs the portfolio alone; same M for each of the nine ETFs vs equal weight. State limits:
correlations are uncertain, shared holdings make it largely repeat the Sharpe comparison, it is
a filter not a ranking, not proof of predictive value.

14. Measurement and forward shadow (design only now)
Write architecture, data model, ledger schema and test plan only. Build only after a candidate
passes the development gates or with written owner approval; until FORWARD_SHADOW_ENABLED use
mocked providers and development replay; no real-provider call may return rows after
2020-12-31. Records hold only what was known at decision time, never backfilled; ledgers are
append-only and tied to the freeze, source commit, config hash, data definition, execution
convention and cost assumptions. Never schedule or activate anything.

15. Repository tree
README.md requirements.txt .gitignore .env PROJECT-STATE.md DECISIONS.md BLOCKERS.md
PROJECT-LEDGER.md | docs/ (SPEC.md AMENDMENTS.md AGENT_INSTRUCTIONS.md SOURCE_ATTRIBUTION.md
archive/) | config/ (universe.yaml research_settings.yaml allowed_hosts.yaml
holdout_manifest.txt holdout_unlock.yaml stress_periods.yaml) | external/alrm_v3_source_export/
(owner-provided) | data/ (raw processed manifests snapshots) | src/ (data strategies
backtesting validation measurement shadow) | tests/ (incl. integrity_audit.py) | logs/ |
experiments/ (preregistration/, EXP-000/...) | results/ | reports/ (interim final).
Add files when needed and document why. Keep research, holdout and forward records separate.

16. Phases
P0 governance, no market data: repo, structure, ledgers, manifest + hash check; inspect
QuantJourney W04/W06/W17 source (code only), record exact specs and provenance; preregistration
(grid, robustness list, costs, thresholds, streams, statistics, timing, W17 spec, A2 metric
list); stress_periods.yaml; trial registry; allowed_hosts.yaml; provider assessment memo
(including the Stooq verification and fallback decision); DEV_END enforcement + tests;
integrity audit. G0.
P1 feasibility: data pipeline on development data only, coverage validation, first-valid-date
table, engine decision, tests A-E, accounting audit, W06 defect check, ALRM reuse audit (if
export present), measurement/shadow design only. G1 package: source audit, ALRM reuse report,
data quality report, engine validation, dependency report, test results, open blockers.
P2 baselines: verify instruments and common coverage, freeze development dataset + hash,
controls, W06-lab, W17, validate performance calculations, baseline standard_metrics CSV and
correlations, reproducible results.
P3 W04 research: grid + robustness configs, walk-forward, statistics, bootstrap, cost
sensitivity, robustness, D-1, A2 outputs, stress periods; select the most defensible candidate
on development data only; record everything.
P4 proposed freeze: package candidate, source commit, config hash, dataset hashes, registry,
results, statistical evidence, limitations, holdout execution script, outcome mapping. G2: the
freeze takes effect only on written owner approval; a rejected proposal is recorded as voided;
G2 does not authorize the holdout or forward shadow. STOP HERE.
P5 holdout, P6 conclusion, P7 forward shadow: owner-authorized only; out of scope.

Appendix A. config/holdout_manifest.txt: UTF-8, LF line endings, exactly one trailing LF.
project=multi-asset-allocation-lab
holdout_start=2021-01-01
holdout_end=2025-12-31
holdout_calendar=NYSE_TRADING_SESSIONS
holdout_inclusive=true
holdout_policy=DO_NOT_INGEST_OR_INSPECT_DURING_DEVELOPMENT
training_end=2020-12-31
forward_shadow_start=2026-11-02
forward_shadow_policy=PROSPECTIVE_OBSERVATION_ONLY
Expected SHA-256 with the single trailing LF:
bf8b80dddf029e68477826e86734c4948b820399a9d8b11305d3079817ae7789
(Without the trailing LF it is e2435db52dba6caa5713d5faf935fd2463e30060008c7b472555cc0e32b5fcb9,
which is wrong.) A mismatch is a blocker; never edit the file to make it match.
