# Source attribution and audit

No third-party source code has been reused or copied into this repository. The following
QuantJourney examples were inspected as source-only research inputs from
`https://github.com/QuantJourneyOrg/quantjourney-bt`. Source was fetched from commit
`16fe1ac6c8345bae922207ee4d2f4eb123a89166` on 2026-10-31. Each file identifies itself as
Apache-2.0 licensed. No code was modified or executed.

| Source file / class | Original behavior inspected | Dependencies | SHA-256 |
|---|---|---|---|
| `strategies/example_weights_04_quarterly_dual_momentum.py` / `QuarterlyDualMomentum` | `_compute_signals` uses 252-session adjusted-close momentum, admits positive returns, selects top 2; `_compute_weights` equal-weights active picks. Quarterly `BQE`, cap 50%. Universe includes VNQ and omits QQQ/IWM. | pandas, QuantJourney `Backtester`, `RebalancePolicy`; source runner also reads QJ credentials and names yfinance. | `32bf7a4f86e234c3587c0dc053a796950e9cf78d5d36fcc522cba54d95ce9bef` |
| `strategies/example_weights_06_signal_change_defensive.py` / `SignalChangeDefensiveRotation` | `_compute_signals` compares `adj_close["SPY"]` with `SMA_200_close["SPY"]`; the SMA indicator is configured on `close`, indicating adjusted close is compared with an unadjusted-close SMA. Risk-on basket: SPY/EFA/EEM/DBC/VNQ; defensive: TLT/IEF/GLD. Equal active weights, 50% cap, signal-change rebalance with 1% threshold. | pandas, QuantJourney `Backtester`, `RebalancePolicy`; SMA indicator. Source runner also reads QJ credentials and names yfinance. | `f39ff18167561fe8d37fb418c1c4a0803fa292860c5407263411e28a2a8b4396` |
| `strategies/example_weights_17_vol_target_trend.py` / `VolTargetTrend` | Signals are SMA(50) > SMA(200), equal-weight active assets, 34% per-asset cap, monthly `BME`; `VolTargetModel` target 10%, 63-session lookback, source cap 1.5x. The source docstring says the estimate uses a strictly prior window. The lab baseline follows SPEC's stricter 1.0x exposure cap and leaves the remainder in cash. | pandas, QuantJourney `Backtester`, `RebalancePolicy`, `VolTargetModel`; SMA indicator. Source runner also reads QJ credentials and names yfinance. | `7ec5a6197548a875d1894185056b184866859475c14c838bbe19fc54422567eb` |

These are static source observations, not a reproduction or performance verification. The
development-only W06 adjustment-mismatch check is recorded in
`logs/w06-defect-check_dev_v3.json`; it compares risk-on signals using unadjusted and adjusted
200-session averages and does not compare strategy performance. The local W06-lab and W17
definitions are fixed by `docs/SPEC.md` and `docs/AMENDMENTS.md`; no QuantJourney execution
engine or API was called. The qj-api-examples repository was not used as an implementation
source.
