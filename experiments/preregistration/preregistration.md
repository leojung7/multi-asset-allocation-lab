# Preregistration — multi-asset-allocation-lab

Status: frozen protocol; Phase 1 feasibility is recorded separately, and no strategy
performance results have been computed. Governing authority: `docs/SPEC.md` sections 1–13 and
`docs/AMENDMENTS.md` A1–A3. This record does not authorize holdout or forward-shadow access.

## Scope and data

- Risky universe: SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC; cash proxy: BIL.
- Warm-up begins 2006-01-01; development is 2007-01-01 through 2020-12-31. Evaluation
  begins only after the entire universe and BIL have the full 12-month lookback. No 2021+
  market data may be requested, persisted, logged, cached, or inspected during development.
- Single source: Yahoo Finance through yfinance `auto_adjust=True`, selected after the three
  Stooq checks documented in `docs/PROVIDER_ASSESSMENT.md`. No vendor merging.
- Daily observations; NYSE sessions; adjusted close for signals and returns. Missing prices
  make that instrument ineligible; never substitute zero or invented values. Flag, do not
  silently delete, duplicates, invalid OHLC, nonpositive prices, >15% daily moves, stale
  prices, symbol inconsistencies, and corporate-action issues.
- BIL's first valid date plus a complete 12-month lookback determines the earliest evaluation
  date; no alternate cash proxy or silent lookback shortening.

## Execution and costs

- Signal information ends at decision-day close D. Trade at D+1 close; returns accrue from
  that execution close. Charge costs at execution on traded notional. No leverage.
- Monthly decisions are the last NYSE session of each month; quarterly decisions are the last
  NYSE session of Mar/Jun/Sep/Dec.
- All strategies use identical data, calendars, timing, and costs. Base cost: 5 bps per side
  per ETF trade; sensitivities: 2, 5, 10, and 20 bps. Strategy code cannot override costs;
  zero-cost performance cannot promote a candidate.

## Registered strategies and controls

- W04 primary grid: lookbacks 3/6/9/12 months × top 2/top 3 × monthly/quarterly = 16
  configurations. Momentum is trailing total return from month-end observations; an ETF is
  eligible only when its return exceeds BIL's over the same lookback. Rank eligible assets;
  ties go to the longer horizon then alphabetical order. Each selected slot receives 1/k;
  unfilled slots remain in cash.
- W04 composite robustness: mean of 3/6/9/12-month returns, eligible only when it exceeds
  BIL's mean over the same windows; top 2/top 3 × monthly/quarterly = 4 configurations.
- W06-original is a development-only defect check; do not silently repair it or call a
  corrected variant a reproduction. Static source inspection indicates adjusted SPY close is
  compared with an SMA computed from `close`; empirical impact awaits Phase 1 data.
- W06-lab baseline: adjusted SPY close versus its 200-day SMA on the same adjusted series;
  risk-on equal-weights SPY/QQQ/IWM/EFA/EEM/GLD/DBC, otherwise 50% IEF and 50% BIL.
- W17 baseline, source-derived and spec-capped: SMA(50) > SMA(200) trend basket; 63-session
  volatility lookback; 10% annual target; maximum total exposure 100%, remainder BIL. The
  source's 1.5x cap is not used.
- Controls: equal weight 1/9 each; 60/40 SPY/IEF (quarterly primary); quarterly 12-month
  trend with one 1/9 slot per risky ETF held only if its 12-month return beats BIL; SPY
  buy-and-hold. Report monthly 60/40 and trend separately. Baselines and controls run on
  monthly and quarterly calendars as specified.
- Trial registry is append-only at `experiments/preregistration/trial_registry.csv`; 16
  primary plus 4 composite robustness configurations are registered. No reserved slots or
  unregistered runs.

## Selection, statistics, and gates

- Nested walk-forward: 60-month initial training, 12-month test folds, 12-month step,
  1-month embargo; rolling-60 and anchored variants. Select highest net training Sharpe per
  fold, freeze, then record OOS returns. Verify selection logic and report stitched OOS and
  best full-sample configuration separately.
- Stream S is stitched OOS, expected to cover about 2012–2020; state the short sample and
  wide intervals in reports. Score comparators on identical dates. Stream F is the
  full-development selection-rule candidate.
- Deflated Sharpe uses registered trial count (maximum 24), plus N=50 and 100. Holm-Bonferroni
  is one-sided, 5% family-wise across five primary comparators.
- Paired stationary bootstrap: 10,000 resamples, mean block 3 months, seed 20261101; 95%
  intervals and 6-/12-month block sensitivities. Record implementation.
- Robustness: leave-one-instrument-out, remove best calendar year, all four costs, all 16
  primary configurations including poor results, anchored and rolling folds, monthly and
  quarterly. Do not select on holdout.
- S gates: at least +1.0 pp annualized net return versus equal weight; at least +0.5 pp versus
  W06-lab and W17; positive versus 60/40 and 12-month trend; max drawdown no more than 2 pp
  worse than the strongest relevant control; positive net benefit at 10 bps; Holm-adjusted
  significance at 5%.
- F gates: Deflated Sharpe confidence at least 95%; versus equal weight, positive for every
  leave-one-instrument-out case and after dropping the best calendar year, and at least half
  of the other 15 primary configurations beat equal weight net of 5 bps (all 16 if composite).
- If a test cannot be computed, report the limitation; never substitute another test.
- D-1 is non-gating: cash-proxy excess Sharpe difference `M = SR_a - rho*SR_p`, paired
  bootstrap intervals for candidate versus equal weight and 60/40 on S and F, 90/10 and 80/20
  monthly blends versus the portfolio alone, and the same M for each risky ETF versus equal
  weight. Correlation uncertainty/shared holdings make it a filter, not a ranking or proof of
  predictive value.

## Descriptive outputs and restrictions

- Apply `docs/AMENDMENTS.md` A2 `standard_metrics.py` identically to every strategy and both
  streams; one CSV output. Include cash exposure average/maximum/minimum and share of days;
  annualized, per-rebalance, and maximum turnover; annual and cumulative costs; effective
  holdings; maximum single weight; maximum/average drawdown, longest drawdown, and recovery
  time; worst rolling 12m/36m return; volatility, downside deviation, Sortino, Calmar; up/down
  capture versus SPY; best/worst calendar year; positive-month/year shares; worst
  month/quarter; and rolling 3y/5y return.
- Pre-registered stress periods are in `config/stress_periods.yaml`; use the same calculation
  for each period, with no additional regime labels. Report counts of the 16 primary configs
  beating equal weight, W06-lab, and W17. Run the relative-momentum-only control only for a
  frozen candidate. Report pairwise and rolling 36-month universe correlations.
- Do not access holdout or forward data, do not enable either unlock flag, do not call the
  QuantJourney API, and do not start Phases 5–7. Adjusted histories may be revised; the
  universe is hindsight-selected, inception dates differ, and history is short.
