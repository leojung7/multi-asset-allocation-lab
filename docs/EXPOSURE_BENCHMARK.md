# Exposure-Matched Benchmark Validation

**Question:** Does timing add value beyond average exposure?

For one asset, let `m = mean(position held)`. The benchmark is
`m * asset_return + (1 - m) * risk_free_return` for every observation. For
multiple assets, each asset is held at its own time-average position; the
remaining average allocation earns the risk-free return. This preserves average
asset exposure while removing variation in timing.

The module reports strategy-minus-benchmark annualized compounded return,
difference in annualized Sharpe ratios over the supplied risk-free return, and
annualized Jensen alpha (the intercept in a regression of strategy excess
returns on benchmark excess returns). Paired stationary bootstrap resamples
strategy, benchmark, and risk-free observations together. It reports a
confidence interval for each quantity. Periods per year, block length,
replicates, confidence level, and seed are supplied as parameters.
Each bootstrap replicate re-estimates average positions from its resampled
blocks before constructing the matched benchmark.

## Interpretation

- A confidence interval entirely above zero is evidence that timing adds value
  under this exposure-matched comparison.
- An interval including zero means the timing edge is not established by this
  test.
- An interval below zero is evidence against a positive timing edge for this
  metric and sample.

This is a **Supplemental Validation Module**, not a mandatory development gate.
Failure to establish a timing edge does **not** invalidate a strategy. A
strategy may still add value through drawdown reduction, volatility reduction,
tail-risk reduction, or other risk management. Interpret those properties
separately using preregistered measures; do not turn this comparison into an
unregistered pass/fail gate.

## Scope and safeguards

The implementation accepts generic Series for single-asset studies and aligned
DataFrames for multiple assets, including long/short or leveraged positions
when the resulting benchmark returns remain valid. Assets are identified only
by caller-supplied columns; the framework contains no asset symbols, external
integrations, or ALRM dependencies. For MUSE or ALRM-related studies, use only data and
preregistration manually supplied and approved for that study. This module
does not connect to either system.
