# New Study Preregistration Template

Before any result or data call, record the study hypothesis, objective, and acceptable
negative or inconclusive outcomes.

## Required preregistration

- Study name, owner, version, date, and source-control revision.
- Hypothesis and falsifiable primary question.
- Universe, instrument identifiers, cash proxy, eligibility, and coverage/lookback rules.
- Primary and secondary comparators, calendars, and identical-data requirements.
- Candidate strategies and the complete parameter grid, tie rules, and trial budget.
- Execution timing, return convention, rebalance schedule, and missing-data policy.
- All-in base costs and sensitivity levels, with cost application rules.
- Training, validation, development, holdout dates, and access/permission controls.
- Selection procedure, embargo, walk-forward folds, and frozen-candidate rule.
- Primary statistics, multiple-testing correction, bootstrap settings, and seed.
- Robustness checks, reporting metrics, thresholds, and outcome-label mapping.
- Data source, adjustment semantics, licensing, provenance, and allowed network hosts.

## Reusable framework modules

Use configured modules from `src/framework/`: `date_policy`, `registry`, `integrity`,
`verification`, `accounting`, `walk_forward`, `deflated_sharpe`, `bootstrap`, and
`standard_metrics` (as implemented for the project). Keep study-specific rules and settings in the study package and config;
do not place study constants or logic in the framework. Add focused tests and run the
framework integrity audit before each commit. No MUSE connection is allowed; any hand-off
must be a manual, owner-written preregistration.
