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