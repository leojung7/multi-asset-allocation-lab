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

A3 (reusability; Class I layout rule; changes no research parameter)
- Keep study-specific code (W04/W06/W17 rules, the 9-ETF universe, the 16+4 grid, gate
  thresholds) in src/studies/w04/ and config files. Reusable code (DEV_END enforcement,
  registry, integrity audit, tests A-E, accounting harness, walk-forward, deflated Sharpe,
  bootstrap, standard_metrics) goes in src/framework/ and must contain no W04-specific
  constants or logic; it takes parameters from config.
- At Phase 4 (or at the stop, if earlier), write docs/STUDY_TEMPLATE.md (max 60 lines):
  what a new study must preregister (hypothesis, universe, comparators, grid, costs,
  thresholds, statistics, holdout dates), and which framework modules it reuses.
- No MUSE connection: MUSE ideas are never read by this repo. Any future hand-off is a
  manual, owner-written preregistration.
