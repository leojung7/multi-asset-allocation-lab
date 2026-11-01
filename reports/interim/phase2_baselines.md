# Phase 2 baseline results

Scope: `dev_v3` common universe, 2008-05-30 through 2020-12-31 (3,171 sessions),
after the full 12-month lookback from 2007-05-30. Signals use adjusted close;
execution is next-session close; costs are 5 bps per side. These are development
baselines, not walk-forward results or candidate selection.

| Strategy | Calendar | Net annualized return | Net Sharpe (0 RF) | Max drawdown | Annualized turnover |
|---|---|---:|---:|---:|---:|
| Equal weight | Monthly | 6.87% | 0.566 | -36.07% | 0.536 |
| Equal weight | Quarterly | 7.29% | 0.605 | -33.74% | 0.379 |
| 60/40 | Monthly | 8.84% | 0.806 | -30.37% | 0.433 |
| 60/40 | Quarterly | 9.38% | 0.866 | -27.80% | 0.333 |
| 12-month trend | Monthly | 4.92% | 0.670 | -11.02% | 2.647 |
| 12-month trend | Quarterly | 3.00% | 0.396 | -21.12% | 1.591 |
| W06-lab | Monthly | 6.99% | 0.632 | -20.34% | 2.994 |
| W06-lab | Quarterly | 4.64% | 0.413 | -28.50% | 1.925 |
| W17 | Monthly | 5.12% | 0.537 | -21.74% | 4.454 |
| W17 | Quarterly | 4.61% | 0.487 | -20.89% | 2.827 |

Sharpe is the annualized arithmetic mean over daily standard deviation, with zero
risk-free rate and a 252-session annualization. The preregistration does not specify
another Sharpe convention.

The optional descriptive sensitivity omitted the full portfolio return on each of
the three dates containing four Class D asset-return pairs, leaving 3,168 sessions
per series. It did not alter signals, weights, or costs. Annualized-return changes
(monthly / quarterly, percentage points) were: equal weight -0.621 / -0.623;
60/40 -0.626 / -0.629; 12-month trend +0.005 / +0.003; W06-lab +0.053 / +0.049;
W17 -0.062 / -0.062. This conservative whole-session deletion is not an isolated
asset-return attribution; the complete metrics are in
`results/baselines/class_d_exclusion_sensitivity_dev_v3.csv`.

The 10x10 daily-return correlation matrix and 36-month rolling pairwise correlations
are in `results/baselines/universe_correlations_dev_v3.csv` and
`results/baselines/rolling_36m_correlations_dev_v3.csv`. The rolling output contains
108,720 dated pair observations and ends on 2020-12-31.

Freeze: `data/manifests/development_freeze_dev_v3.json`; dataset SHA-256
`2136781cc21c4329f6f8ede7aa5e0432596925df148ac67232bbd9616c1e6221`; source commit
before baseline execution `c15e30f124afdd4e050deaea7e4c78719ff6a7ae`.

Limitations: Four EFA/EEM observations were not independently corroborated and
remain documented as Class D. The dataset is single-source and unverified against
an independent permitted provider; that comparison remains a G2 precondition.
Universe history is hindsight-selected, inception dates differ, and results cover
development only. Yahoo data are for private, non-commercial research; raw data
must not be committed, redistributed, shared, or published. No holdout or
post-2020-12-31 market data were accessed.
