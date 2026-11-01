## 2026-10-31 — Phase 0

- Executed and verified: bootstrap commit `26ea45e30cb97ad256581c9a385f94ccc5b52ff6`, tagged `bootstrap-complete`; governance documents were copied from the supplied blocks and the manifest hash matched Appendix A.
- Executed and verified: static audit of W04, W06, and W17 Python source at QuantJourney commit `16fe1ac6c8345bae922207ee4d2f4eb123a89166`; source hashes and behavior are recorded in `docs/SOURCE_ATTRIBUTION.md`. No source code was reused or executed.
- Executed and verified: three Stooq checks returned a browser challenge or HTML response; no market-price data body was downloaded. Selected the pre-approved Yahoo Finance/yfinance fallback and recorded its `auto_adjust` method and licensing caveat in `docs/PROVIDER_ASSESSMENT.md`.
- Executed and verified: preregistered 16 primary and 4 composite robustness configurations, fixed protocol, stress periods, allowed hosts, and development-end enforcement.
- Executed and verified: fast suite ran 3 tests with 0 failures; integrity audit passed; manifest SHA-256 was `bf8b80dddf029e68477826e86734c4948b820399a9d8b11305d3079817ae7789`.
- Blocked at configured stop: G0/G1 approval is not recorded because engine tests A-E and accounting audit are Phase 1 requirements; `STOP_AFTER_PHASE` remains 0. No market data or later phase work was started.
- Executed and verified: Phase 0 committed as `70dba191435743bba651bebe89bf77fa55f97bd9` and tagged `phase0-complete`.

## 2026-10-31 — Owner amendment A3

- Executed and verified: Recorded A3 verbatim in `docs/AMENDMENTS.md`; it changes no research parameter, threshold, cost, grid, statistic, gate, holdout date or policy, or study outcome.
- Executed and verified: `STOP_AFTER_PHASE` raised to 2 by the owner. Continue from Phase 1; Phase 0 will not be repeated.
- Executed and verified: Added the reusable-study template at the configured earlier stop (Phase 2); it lists the required preregistration fields and reusable framework modules.
- Executed and verified: No MUSE data, ideas, code, or systems were accessed; any future hand-off remains manual and owner-written.
- Correction: The Phase 0 stop note above records the state before this owner amendment. `STOP_AFTER_PHASE` is now 2; Phase 1 is authorized and underway. Phase 0 will not be repeated.
- Executed and verified: framework scan found no W04/W06/W17 symbols, universe tickers, cash proxy, study date, manifest digest, cost, or grid constants under `src/framework/`. Fast suite: 3 passed, 0 failed; integrity audit passed. `docs/STUDY_TEMPLATE.md` is 28 lines.

## 2026-10-31 — Phase 1 feasibility

- Executed and verified: produced immutable `dev_v3` from the previously persisted, development-bounded raw files; 37,385 rows across 10 instruments, ending 2020-12-31, with zero missing XNYS sessions. No post-DEV_END row was persisted or logged. The dependency versions match `logs/dependency_versions.csv`.
- Executed and verified: an IEEE-754 two-ULP comparison guard removed 34 representation-only OHLC flags; no OHLC violations remain in v3. This Class I numeric comparison change does not alter the 15% daily-move flag or any study parameter.
- Executed and verified: v3 has 1,702 pending quality flags: 1,698 unchanged closes and four >15% moves (EFA/EEM on 2008-10-13, EEM on 2008-10-15 and 2008-10-28). Every row remains present. BIL accounts for 1,459 unchanged closes, with a longest unchanged run of 18 sessions. No disposition was assigned.
- Executed and verified: engine tests A-E passed; fast suite ran 12 tests with 0 failures and the integrity audit passed. Independent accounting on a 10-asset real-price basket covered 3,424 sessions and matched returns, weights, turnover, costs, and cumulative return within 8.88e-16 (required tolerance 1e-6).
- Executed and verified: the development-only W06 defect check compared the source-indicated adjusted-close/unadjusted-SMA signal with the adjusted-series correction over 3,525 sessions. Signals differed on 2,661 sessions; risk-on shares were 2.8% and 78.3%, respectively. No strategy performance comparison was run.
- Executed and verified: wrote `docs/MEASUREMENT_SHADOW_DESIGN.md`; it is design-only and does not enable a scheduler, live provider, or forward shadow. The optional ALRM source export remains absent. No MUSE material was accessed.
- Blocked at G1: unresolved Class V data-quality flags and unreviewed Yahoo data-use terms prevent A1 pre-approval. Phase 2 performance baselines, dataset research freeze, and strategy results were not run. `STOP_AFTER_PHASE` remains 2; no holdout or forward data was accessed.
- Correction: `dev_v2` was generated during dependency restoration and its version check failed. It is retained for traceability, not used for the final evidence; `dev_v3` was regenerated under the recorded dependency versions, and all final Phase 1 evidence references v3.

## 2026-10-31 — Phase 1 data-quality investigation

- Executed and verified: accounted for all 1,702 `dev_v3` flags in append-only `data/manifests/flag_dispositions.csv`: 1,698 Class A unchanged closes and four Class D daily moves; no Class B or C flags. The other 239 unchanged-close flags are DBC 64, EEM 30, EFA 31, GLD 16, IEF 36, IWM 10, QQQ 22, SPY 11, and TLT 19.
- Executed and verified: BIL had 1,465 unchanged raw closes and 1,459 unchanged adjusted closes; all had positive volume. Annual counts, adjusted streak lengths, and rate-period comparison are in `reports/interim/data_quality_investigation.md`. Repeated closes cluster in near-zero-rate years; v1 flags every flat session and over-flags normal tick-level carry.
- Executed and verified: added a parameterized stale-price v2 rule (10-session unchanged streak or unchanged close with zero volume). On v3 it flags 129 dates, all BIL; 1,569 of v1 unchanged-close flags are no longer flagged; no risky ETF is v2-flagged. V1 manifests remain unchanged.
- Executed and verified: examined exactly four flagged EFA/EEM event windows (three sessions either side) using bounded Yahoo raw/adjusted fields and same-day adjusted returns of the other universe ETFs. Raw/adjusted returns agree; Yahoo shows no split or distribution; cross-asset moves are consistent with market stress. No independent permitted source is available, so all four remain Class D pending corroboration. Price details stay in a git-ignored local file and are not committed.
- Executed and verified: recorded owner approval for private, non-commercial Yahoo research and the prohibitions on committing, sharing, redistributing, or publishing raw data. Applicable Yahoo terms remain in force; the licensing blocker is resolved under these restrictions.
- Executed and verified: investigation report is 80 lines; fast suite ran 13 tests with 0 failures and integrity audit passed. No Phase 2 baselines or post-DEV_END data were accessed.
- Blocked by Class D: four extreme risky-asset return observations remain uncorroborated and unremediated. Recommendation: remain blocked before Phase 2 until an independent allowed source is available or the owner approves a documented conservative return-pair remediation.

## 2026-10-31 — Owner decision on Class D observations

- Executed and verified: owner accepted the four EFA/EEM events as "Unresolved but retained market observations." Preserved all Class D classifications and data-quality investigation artifacts; appended owner-decision dispositions without replacing the earlier classification rows.
- Executed and verified: added the required limitation verbatim to the investigation report: "Four EFA/EEM observations were not independently corroborated and remain documented as Class D."
- Executed and verified: appended the resolved-by-owner-decision entry in `BLOCKERS.md`; Phase 2 is authorized with the four retained Class D events as an explicit caveat. No data, cost, gate, threshold, holdout rule, or preregistered statistic was changed.

## 2026-10-31 — Phase 2 baseline preparation

- Executed and verified: confirmed the configured `dev_v3` dataset, common-coverage lookback, fixed universe, base cost, and four owner-accepted Class D return pairs. No post-DEV_END observations were used.
- Executed and verified: added reusable `src/framework/standard_metrics.py` and study-specific baseline and correlation calculations under `src/studies/w04/`. Added focused tests for metric validation and strategy target write-back; all 16 fast tests passed and the integrity audit passed.
- Not yet executed: Phase 2 performance baselines, Class D sensitivity, correlation outputs, and development freeze. They will be run only after this source state is committed so the freeze records the exact source commit.

## 2026-11-01 — Phase 2 baselines

- Executed and verified: committed baseline source as `c15e30f124afdd4e050deaea7e4c78719ff6a7ae`, then ran five baselines on monthly and quarterly calendars with the configured 5 bps-per-side cost. The common evaluation is 2008-05-30 through 2020-12-31 (3,171 sessions); no Phase 3 or holdout work was started.
- Executed and verified: froze `dev_v3` with SHA-256 `2136781cc21c4329f6f8ede7aa5e0432596925df148ac67232bbd9616c1e6221`; common coverage begins 2007-05-30 and the full 12-month lookback ends at the 2008-05-30 evaluation start. Freeze metadata records source commit, configuration hashes, universe, dates, and the Class D limitation.
- Executed and verified: wrote 10 standard-metrics rows, 10 optional sensitivity rows, the 10x10 return-correlation matrix, and 108,720 rolling 36-month correlation observations. The descriptive sensitivity excludes whole portfolio return sessions on three dates containing four Class D return pairs; this conservative deletion does not isolate asset-level attribution.
- Executed and verified: fast suite ran 16 tests with 0 failures; integrity audit passed after outputs were generated. Manifest SHA-256 matched Appendix A; `config/allowed_hosts.yaml` is unchanged from G0; `dev_v3` contains 37,385 rows and zero observations after 2020-12-31.
- Limitations carried forward: four EFA/EEM observations remain Class D; data are single-source and independent comparison remains a G2 precondition; universe is hindsight-selected, inception dates differ, and the optional ALRM export is absent. Stop at Phase 2.

## 2026-10-31 — Owner authorization for Phase 3

- Executed and verified: owner authorized Phase 3 and raised `STOP_AFTER_PHASE` from 2 to 3. No research parameter, preregistration, registry entry, cost, gate, statistic, or holdout control is changed.
- Reuse check: Phase 2 frozen dataset, metrics, and correlation outputs exist and match their recorded hashes. No Phase 3 W04 grid, walk-forward, robustness, bootstrap, or cost-sensitivity output exists; those are not derivable from aggregate Phase 2 metrics, so compute them once from the frozen `dev_v3` dataset.

## 2026-10-31 — Phase 3 implementation

- Executed and verified: added reusable walk-forward, paired stationary-bootstrap, and Deflated Sharpe helpers plus the W04 Phase 3 runner and focused tests. Reused the frozen `dev_v3` dataset and Phase 2 baseline/correlation artifacts; no Phase 3 computation has run.
- Executed and verified: `python -m py_compile` succeeded; fast suite ran 23 tests with 0 failures and the integrity audit passed. The frozen protocol, costs, gates, thresholds, trial registry, holdout controls, and dataset remain unchanged.
- Executed and verified: committed the Phase 3 source and focused tests as `0b8370b433d094d5d2056584aa910ca9d0d0063b`; the worktree is ready for the single frozen-dataset Phase 3 run.

## 2026-10-31 — Phase 3 execution correction

- Correction: the exact source commit is `0b8370b758903a7e796b42985d8035020a13d8fb`; the prior entry recorded an incorrect hash.
- Executed but rejected: initial Phase 3 output had six S-stream bootstrap comparisons because the descriptive SPY buy-and-hold control entered the preregistered five-comparator Holm family. The gate result and output package are invalid; retain no conclusions from them.
- Remediation: limit S-stream inference to the five preregistered comparators while retaining SPY buy-and-hold in descriptive metrics. The frozen data and protocol are unchanged; rerun only after committing this correction.
- Executed and verified: committed the inference correction as `4578450f8bcab4b3bc900c8edb2d48cff0992234` and removed only the rejected generated `results/phase3` package; no frozen inputs or prior-phase artifacts were changed.

## 2026-10-31 — Phase 3 results

- Executed and verified: completed the registered 16-primary/4-robustness W04 grid, rolling and anchored walk-forward, cost sensitivity, bootstrap, Deflated Sharpe, robustness, stress, D-1, standard-metrics, and candidate-selection outputs using frozen `dev_v3` (`2136781cc21c4329f6f8ede7aa5e0432596925df148ac67232bbd9616c1e6221`). Phase 2 metrics and correlation artifacts were reused; no holdout or post-DEV_END observations were used.
- Executed and verified: output manifest hashes, frozen configuration hashes, expected row counts, five-comparator bootstrap families, and development date bounds all passed. The one `2021-01` walk-forward end is an exclusive period boundary; the last observed date is 2020-12-31. The 2022 stress row is marked outside development.
- Executed and verified: fast suite ran 23 tests with 0 failures; integrity audit passed. The selected full-development configuration is `W04-N3-K3-M`, ranked first by net Sharpe. All 14 gate checks failed; recommendation is **stop**, not continue to Phase 4. Only 3/16 primary configurations beat equal weight; the candidate's Deflated Sharpe confidence is 69.6%.
- Limitations: four EFA/EEM observations remain documented Class D; the data are single-source, independent comparison remains a G2 precondition, the universe is hindsight-selected, ETF inception dates differ, and the optional ALRM export is absent.
- Executed and verified: committed the result package, manifest, and completion record as `c104407f7a02b50d4ddf30a1664257e53f91b1c4`; Phase 3 is complete and no Phase 4 work is authorized or recommended.

## 2026-10-31 — W04 study closure

- Executed and verified: archived the final W04 ranking, gate outcome, limitations, and `W04_REJECTED_FOR_ADVANCEMENT` status in `docs/W04_FINAL_OUTCOME.md`. No candidate advanced; no Phase 4 freeze or holdout execution is authorized. This is a study outcome, not a judgment on momentum investing generally.
- Executed and verified: reviewed `src/framework/`; no W04/W06/W17-specific logic or constants were found. Documented reusable modules and purposes in `docs/FRAMEWORK_OVERVIEW.md`; no framework behavior changed.
- Executed and verified: refreshed `docs/STUDY_TEMPLATE.md` with required preregistration fields, explicit no-MUSE/no-automatic-ALRM terms, and the requirement for a new owner-approved preregistration for every study.
- Future studies must preserve the reusable framework and be independently preregistered and owner-approved. No research computations, holdout access, or W04 reruns were performed during closure.
- Executed and verified: closure validation ran the fast suite (23 passed, 0 failed) and standalone integrity audit (passed, zero errors). GitHub readiness checks confirmed a clean worktree after validation logs are committed, existing tags intact, and no raw data tracked or staged.

## 2026-11-01 — Framework maturity enhancement

- Implemented reusable exposure-matched benchmark validation with single- and multi-asset inputs, paired stationary bootstrap intervals, reproducible seeds, annualized return/Sharpe differences, and annual Jensen alpha. No OPTION_AC_V1 implementation was present in this repository; reused the existing stationary-bootstrap helper and the owner-specified benchmark definition.
- Added a configuration-driven one-command validation runner, immutable per-study report archive, config template, archival policy, benchmark documentation, framework overview, and changelog.
- Recommendation: automatically execute integrity, accounting, leakage, bootstrap, walk-forward schedule, exposure benchmark, and DSR checks. Exposure matching is supplemental; DSR becomes a decision gate only when its threshold is preregistered. PASS is eligible for future consideration; FAIL is archived, never deleted.
- No historical study, W04, MUSE, or ALRM execution; no research or holdout data were accessed.
- Executed and verified: 28 fast tests passed with 0 failures; standalone integrity audit passed with zero errors. Runner report generation was tested using temporary synthetic data only.