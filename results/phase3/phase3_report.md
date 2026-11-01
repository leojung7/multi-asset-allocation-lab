# Phase 3 W04 candidate-selection package

Status: complete. Frozen dataset SHA-256: `2136781cc21c4329f6f8ede7aa5e0432596925df148ac67232bbd9616c1e6221`. Development only through 2020-12-31.

Selected full-development primary configuration: **W04-N3-K3-M**. Selection ranks the 16 primary configurations by full-development net Sharpe; this is Stream F and is in-sample, not OOS.

## Primary configuration ranking

| Rank | Trial | Net annualized return | Net Sharpe | Max drawdown |
|---:|---|---:|---:|---:|
| 1 | W04-N3-K3-M | 9.032% | 0.692 | -33.291% |
| 2 | W04-N3-K2-M | 9.007% | 0.631 | -35.578% |
| 3 | W04-N6-K3-M | 7.717% | 0.606 | -19.593% |
| 4 | W04-N6-K2-M | 6.047% | 0.449 | -30.703% |
| 5 | W04-N3-K3-Q | 5.788% | 0.426 | -37.893% |
| 6 | W04-N3-K2-Q | 5.948% | 0.424 | -32.332% |
| 7 | W04-N12-K3-M | 4.949% | 0.424 | -25.753% |
| 8 | W04-N9-K3-M | 4.239% | 0.382 | -28.347% |
| 9 | W04-N12-K2-M | 2.338% | 0.225 | -36.868% |
| 10 | W04-N9-K2-M | 2.104% | 0.213 | -43.783% |
| 11 | W04-N9-K3-Q | 1.890% | 0.202 | -29.583% |
| 12 | W04-N6-K2-Q | 1.279% | 0.160 | -41.867% |
| 13 | W04-N9-K2-Q | 1.238% | 0.157 | -41.746% |
| 14 | W04-N6-K3-Q | 0.996% | 0.143 | -40.628% |
| 15 | W04-N12-K3-Q | 0.932% | 0.138 | -38.930% |
| 16 | W04-N12-K2-Q | -1.119% | 0.028 | -42.909% |

## Walk-forward

Rolling folds: 8; anchored folds: 8. Both use 60-month training, 12-month tests and steps, and one-month embargo. Any final partial test segment is identified in `walk_forward_folds.csv`.

## Methods and interpretation

Base cost is 5 bps per side. `cost_sensitivity.csv` reports 2/5/10/20 bps for the full registered W04 surface, descriptive controls, and both stitched walk-forward streams; fold selections remain those selected at base cost.
Paired stationary bootstrap: 10,000 resamples, seed 20261101, mean blocks 3/6/12 months; Holm adjustment is applied to the five one-sided 3-month-block tests within each stream. Deflated Sharpe uses N=21, 50, and 100.
Leave-one-instrument-out cases positive versus equal weight: 9/9. Dropping the best candidate calendar year (2020) remains positive versus equal weight.
Economic merit is assessed by gates 1-5; statistical evidence by gate 6; robustness by gate 8, cost sensitivities, and the full parameter surface. Generalizability remains limited by the short stitched OOS window, single-source data, hindsight-selected universe, and the four retained Class D events.

## Complexity versus benefit

| Dimension | Selected configuration |
|---|---|
| Inputs | Adjusted daily closes for the nine risky ETFs and BIL |
| Parameters | (3,) month lookback; top 3 |
| Rebalancing | monthly; annualized turnover 9.374 |
| Data needs | Full common-coverage universe and BIL, including the 12-month warm-up |
| Net annualized return difference vs 12-month trend | +4.111% |
| Net annualized return difference vs 60/40 | +0.195% |

## Parameter surface

Primary configurations beating controls by annualized net return: equal_weight: 3/16, W06_lab: 5/16, W17: 6/16.

## Development gates

| Stream | Gate | Result |
|---|---|---|
| S_rolling | gate_1_vs_equal_weight_plus_1pp | FAIL |
| S_rolling | gate_2_vs_W06_and_W17_plus_0_5pp | FAIL |
| S_rolling | gate_3_positive_vs_60_40_and_trend | FAIL |
| S_rolling | gate_4_drawdown_within_2pp_of_strongest_sharpe_control | FAIL |
| S_rolling | gate_5_positive_net_benefit_at_10bps | FAIL |
| S_rolling | gate_6_holm_significant_vs_all_five | FAIL |
| S_anchored | gate_1_vs_equal_weight_plus_1pp | FAIL |
| S_anchored | gate_2_vs_W06_and_W17_plus_0_5pp | FAIL |
| S_anchored | gate_3_positive_vs_60_40_and_trend | FAIL |
| S_anchored | gate_4_drawdown_within_2pp_of_strongest_sharpe_control | FAIL |
| S_anchored | gate_5_positive_net_benefit_at_10bps | FAIL |
| S_anchored | gate_6_holm_significant_vs_all_five | FAIL |
| F | gate_7_deflated_sharpe_confidence_at_least_95pct | FAIL |
| F | gate_8_leave_out_drop_year_and_grid_count | FAIL |

Recommendation: **stop**. This is a Phase 3 recommendation only; it does not authorize or start Phase 4.

## Limitations

Four EFA/EEM observations were not independently corroborated and remain documented as Class D. The data are single-source; independent comparison remains a G2 precondition. Universe history is hindsight-selected, ETF inception dates differ, and the sample is short. The 2022 stress period was not evaluated because it lies beyond DEV_END. Yahoo use is private, non-commercial only; raw data are not included.

## Reproducible outputs

See the adjacent CSV/JSON outputs for standard metrics, cost sensitivities, walk-forward folds, robustness, stress metrics, bootstrap intervals, Deflated Sharpe, D-1 diagnostics, and gate evidence. Phase 2 frozen metrics and correlations were reused as baseline verification; no Phase 2 outputs were regenerated.
