# Decisions

Owner-approved amendments (copied verbatim from docs/AMENDMENTS.md):

A1 (autonomy; owner-approved)
- Run phases continuously up to STOP_AFTER_PHASE. G0 and G1 are PRE-APPROVED if ALL hold:
  manifest SHA-256 equals SPEC Appendix A; DEV_END tests pass; zero rows dated after
  2020-12-31 persisted or logged; engine tests A-E and accounting audit pass; integrity audit
  passes; no open critical blocker. Else stop and report. If they hold, write a 3-line gate
  note in PROJECT-LEDGER.md and continue.
- Grid, costs, thresholds, streams, statistics, timing: approved as written.
- Provider and cash proxy per SETTINGS. Default O2 applies. O1: single-source, label datasets
  SINGLE-SOURCE-UNVERIFIED, independent comparison is a G2 precondition.
- W06-lab and W17 specs: take rules from QuantJourney source code (SPEC 8), record in the
  preregistration; treated as approved.

A2 (descriptive additions; non-gating; outside the trial budget; change nothing in A1, grid,
costs, thresholds, statistics, timing or flags)
1 src/validation/standard_metrics.py, applied identically to every strategy and both streams,
  one CSV output, no chat narration: cash exposure (avg/max/min, share of days with cash),
  turnover (annualized, per rebalance, max), costs (annual, cumulative), effective holdings
  (1/sum w^2), max single weight, max/avg drawdown, longest drawdown, recovery time, worst
  rolling 12m/36m return, volatility, downside deviation, Sortino, Calmar, up/down capture vs
  SPY, best/worst calendar year, % positive months/years, worst month/quarter, rolling 3y/5y
  return.
2 config/stress_periods.yaml created in Phase 0 BEFORE any result: 2008-09, 2011, 2015-16,
  2018, 2020, 2022; same function per period; no other regime labels.
3 Parameter-surface counts: how many of the 16 configs beat equal weight, W06-lab, W17.
4 One relative-momentum-only run for the frozen candidate only, logged as a control.
5 Pairwise correlation matrix and rolling 36-month correlation of the universe.
6 tests/integrity_audit.py before each commit: no data after DEV_END, no holdout access, no
  unregistered experiment, no hash mismatch, no missing provenance, no failed tests, manifest
  unchanged, only allowed hosts.
7 Final report adds: the distinction statistically significant / economically meaningful /
  robust / generalizable, and a short complexity-vs-benefit table (inputs, parameters,
  rebalancing, turnover, data needs, gain over 12-month trend and 60/40).
Not approved: whipsaw event analysis, regime classification, future-research items.

Class I — OHLC bound checks allow at most two floating-point ULPs to avoid false invalid flags
from representation rounding; the 15% daily-move flag and all research parameters remain
unchanged.

Class I — selected the transparent local engine and independent accounting harness; engine
tests A-E and the real-basket comparison passed without invoking the QuantJourney engine/API.

Class I — added configurable stale-price rule v2: flag unchanged closes in runs of at least
10 sessions or unchanged closes with zero volume; retain v1 flags and outputs unchanged.

Class V — owner approved Yahoo Finance data for private, non-commercial research only; raw data
must never be committed, redistributed, shared in a repository, or published. Applicable Yahoo
terms remain in force; this resolves the prior licensing blocker within those restrictions.

Class V — owner accepts the four EFA/EEM Class D observations as "Unresolved but retained
market observations." Retain all rows and Class D classifications, disclose the limitation,
and proceed to Phase 2 with caveats.

2026-10-31: Use GitHub's raw-content host, in addition to github.com, only to read permitted strategy source files and compute source hashes without cloning a repository.
2026-10-31: Switched the primary provider to Yahoo Finance via yfinance auto_adjust after three unsuccessful Stooq checks, as pre-authorized in docs/AGENT_INSTRUCTIONS.md.
2026-10-31: Use standard-library-only Phase 0 guards and audits; defer market-data and statistical dependencies until their phase requires them.
2026-10-31: Applied owner-approved A3; moved reusable development-date enforcement and integrity-audit logic toward parameterized src/framework modules, with study-specific settings kept in config.
2026-10-31: Phase 1 data and portfolio calculations use pandas, NumPy, PyArrow, and yfinance; versions are constrained by major compatibility range in requirements.txt, while each run records installed versions for reproducibility.
2026-10-31: Keep provider-delivered price files and derived Parquet datasets local and ignored by Git; commit only non-price provenance, validation summaries, and code to avoid redistributing market data.
2026-10-31: Owner authorized Phase 3 and raised STOP_AFTER_PHASE to 3; preserve the frozen protocol, data, and trial registry, and stop after Phase 3.
2026-10-31: Class I — Phase 3 uses parameterized framework folds, stationary bootstrap, and Deflated Sharpe helpers; the W04 runner retains the frozen 16+4 registry, adds the preregistered SPY buy-and-hold descriptive control, and reports cost sensitivities without changing gates or selection.
2026-10-31: Owner decision — close W04 as W04_REJECTED_FOR_ADVANCEMENT. No candidate advanced, no Phase 4 package or holdout execution is authorized, and no W04 optimization or rerun is permitted. Preserve the reusable framework; every future study requires a new owner-approved preregistration.
2026-11-01: Class I — run integrity, accounting, leakage, bootstrap reproducibility, walk-forward schedule checks, exposure benchmark, and DSR automatically from a study config. Treat exposure matching as supplemental; DSR thresholds are gates only when preregistered. PASS means eligible for consideration; FAIL means archive. No W04 or model research was run.
