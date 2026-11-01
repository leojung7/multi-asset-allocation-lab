# New Study Preregistration Template

Complete and approve this record before any study data call, result generation,
or computation that could affect a study decision. Every study requires a new
owner-approved preregistration.

## Study identification

- Study name, owner, version, date, source revision:
- Falsifiable hypothesis and primary question:
- Expected negative or inconclusive outcomes:

## Frozen design

- Universe, identifiers, cash proxy, eligibility, coverage and lookback:
- Primary and secondary comparators, calendars, and identical-data rules:
- Strategies and complete candidate grid, tie rules, trial budget:
- Execution timing, return convention, rebalance schedule, missing-data policy:
- Base costs, cost sensitivities, and application rules:
- Thresholds, gates, and decision rules for advancement, rejection, or inconclusive:
- Development, validation, and holdout dates; access controls:
- Statistics, multiple-testing correction, bootstrap settings, seeds:
- Walk-forward design, robustness checks, and candidate selection:
- Data sources, adjustment semantics, licensing, provenance, allowed hosts:

## Framework reuse and governance

- Framework modules to reuse: DEV_END/date policy, registry, integrity audit,
  accounting validation, walk-forward, bootstrap, Deflated Sharpe, standard
  metrics, leakage protections, dataset hashing, and optional
  `exposure_benchmark` for timing versus average exposure.
- Record study-specific modules and configuration separately; do not put study
  constants or strategy logic in `src/framework/`.
- No MUSE integration: MUSE ideas are never read by this repository.
- No automatic ALRM integration; any hand-off must be manual and owner-written.
- A new owner-approved preregistration is required for every study.
- Complete `templates/study_config.yaml` and use
  `python scripts/validate_study.py path/to/study_config.yaml` to generate
  validation reports. Supplemental exposure benchmarking is not a mandatory
  development gate.
- Define permitted reports, reproducibility artifacts, and stop conditions:
