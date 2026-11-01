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