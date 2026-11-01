# Reusable Framework Overview

`src/framework/` contains study-independent utilities. A repository search found
no W04, W06, or W17 constants or logic in these modules. Study parameters and
strategy-specific rules belong in each study package and its configuration.
No framework behavior was changed for W04 closure.

| Capability | Module | Purpose |
|---|---|---|
| DEV_END enforcement | `date_policy.py` | Validates request ranges and bounds returned rows before persistence. |
| Registry | `registry.py` | Loads append-only registries and rejects blank or duplicate identifiers. |
| Integrity audit | `integrity.py` | Checks data dates, provenance and SHA-256 hashes, allowed hosts, experiment registration, flags, and manifest integrity. |
| Walk-forward | `walk_forward.py` | Builds configurable rolling/anchored folds with embargo and selects using training returns only. |
| Bootstrap | `bootstrap.py` | Generates reproducible stationary-bootstrap indices and paired return inference. |
| Deflated Sharpe | `deflated_sharpe.py` | Estimates Deflated Sharpe confidence for a supplied return series and trial count. |
| Accounting validation | `accounting.py` | Independently accounts for portfolio returns, weights, turnover, costs, and cumulative return; compares to engine output. |
| Standard metrics | `standard_metrics.py` | Calculates validated common portfolio and risk metrics from aligned inputs. |
| Leakage protections | `verification.py` | Rejects post-decision feature timestamps and tests invariance to future-data perturbations. |
| Dataset hashing | `integrity.py` | Computes SHA-256 and verifies recorded dataset and manifest hashes during audits. |
| Backtesting engine | `backtesting.py` | Applies target weights, execution lag, turnover, and configured transaction costs. |
| Data validation | `data_validation.py` | Validates OHLC rows, missing sessions, daily moves, and stale-price conditions from parameters. |

`tests/` contains focused framework and study tests; `tests/run_fast.py` runs
the fast suite and integrity audit. Integrity policy and date boundaries are
provided by configuration rather than W04-specific constants in the framework.
