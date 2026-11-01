# W04 Final Outcome

Status: **W04_REJECTED_FOR_ADVANCEMENT**

This is a study outcome only, not a judgment on momentum investing generally.

## Study question

Does W04 dual-momentum ETF allocation improve, after costs, on W06-lab, W17,
equal weight, 60/40, and 12-month trend?

## Study scope

- Nine risky ETFs: SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC; BIL cash proxy.
- Development through 2020-12-31; 16 primary configurations and 4 composite
  robustness configurations, with registered monthly and quarterly schedules.
- Frozen development dataset (`dev_v3`) SHA-256:
  `2136781cc21c4329f6f8ede7aa5e0432596925df148ac67232bbd9616c1e6221`.
- No holdout was accessed. No Phase 4 freeze package is required or produced.

## Final candidate ranking

Ranked by full-development net Sharpe (in-sample Stream F):

| Rank | Configuration | Net annualized return | Net Sharpe | Max drawdown |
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

## Gate outcome

All 14 development gate checks failed: gates 1–6 in both rolling and anchored
walk-forward streams, and gates 7–8 in Stream F. Only 3 of 16 primary
configurations beat equal weight. The selected candidate's Deflated Sharpe
confidence was 69.6%, below the 95% threshold.

## Limitations

Four EFA/EEM observations were not independently corroborated and remain Class D.
The data are single-source; independent comparison remains a G2 precondition.
The universe was hindsight-selected, ETF inception dates differ, and the stitched
out-of-sample window is short. 2022 stress was outside DEV_END and not evaluated.
Yahoo data use is limited to private, non-commercial research; raw data are not
shared. No holdout execution is authorized.

## Final recommendation

Do not advance W04. No candidate was produced, and no Phase 4 freeze package or
holdout execution is authorized. Any future study requires a new owner-approved
preregistration. This rejection does not establish that momentum investing
generally is ineffective.
