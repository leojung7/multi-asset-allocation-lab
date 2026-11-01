# Phase 1 data-quality investigation

Investigation date: 2026-10-31. Scope: `dev_v3` only; no observations after 2020-12-31.
No new hosts were contacted. The only additional provider requests used already-allowed Yahoo
hosts and were date-bounded to DEV_END. The 1,702 v1 flags are all accounted for below.

## Classification and disposition

| Class | Count | Finding |
|---|---:|---|
| A - expected/benign | 1,698 | Unchanged closes with positive volume; see instrument counts and BIL analysis. |
| B - vendor artifact | 0 | No artifact confirmed. |
| C - exclude/remediate | 0 | No confirmed vendor or normalization error. |
| D - cannot determine | 4 | EFA/EEM extreme moves lack independent-source corroboration; return pairs remain unresolved. |

The 1,698 `unchanged_close` flags comprise BIL 1,459 and other risky ETFs 239:
DBC 64, EEM 30, EFA 31, GLD 16, IEF 36, IWM 10, QQQ 22, SPY 11, and TLT 19.
The remaining four flags are `daily_move_exceeds_limit`: EEM 2008-10-13, 2008-10-15,
2008-10-28, and EFA 2008-10-13. No other rule or instrument had flags in `dev_v3`.
All 1,702 row-level decisions, reasons, and dispositions are in
`data/manifests/flag_dispositions.csv`; no price observations are included there.

## BIL repeated closes

| Year | Sessions | Unchanged raw close | Unchanged adjusted close | Longest adjusted streak | Zero-volume rows |
|---:|---:|---:|---:|---:|---:|
| 2007 | 150 | 20 | 20 | 2 | 0 |
| 2008 | 253 | 52 | 52 | 3 | 0 |
| 2009 | 252 | 89 | 85 | 11 | 0 |
| 2010 | 252 | 140 | 140 | 9 | 0 |
| 2011 | 252 | 141 | 140 | 18 | 0 |
| 2012 | 250 | 160 | 160 | 18 | 0 |
| 2013 | 252 | 138 | 138 | 7 | 0 |
| 2014 | 252 | 130 | 131 | 8 | 0 |
| 2015 | 252 | 123 | 123 | 10 | 0 |
| 2016 | 252 | 115 | 114 | 10 | 0 |
| 2017 | 251 | 101 | 101 | 6 | 0 |
| 2018 | 251 | 69 | 69 | 4 | 0 |
| 2019 | 252 | 71 | 71 | 3 | 0 |
| 2020 | 253 | 115 | 115 | 7 | 0 |

There are 1,465 raw-close and 1,459 adjusted-close repeats; volume is positive on every
observation. Adjusted-close repeats cluster in near-zero-rate years (51.2% of sessions in
2009-2015 and 2020 versus 30.3% in other years; 2016 transition year: 45.2%). The similar
raw/adjusted repeat counts and positive volume support benign tick-level carry in a short-term
T-bill ETF; they do not prove every flat quote is executable. The v1 one-day detector
over-flags this behavior.

Versioned rule v2 flags an unchanged close only when it is in a streak of at least 10 sessions
or has zero volume. On `dev_v3`, v1's 1,698 unchanged-close flags become 129 v2 flags (all BIL,
all positive-volume long streak rows); 1,569 are no longer flagged. No risky ETF is flagged by
v2. The original v1 manifest is unchanged; v2 settings and outputs are versioned separately.

## EFA/EEM moves above 15%

For the four events, Yahoo's unadjusted and adjusted daily returns agree; provider action fields
show no split or distribution. Other universe ETFs show contemporaneous, directionally broad
market moves. These observations favor a market event over a split, distribution adjustment,
or normalization error, and show no internal evidence of a Yahoo artifact. Stooq was not
verified in Phase 0 and is not an available/approved independent source; no second permitted
provider is available. Therefore each event is Class D, not cleared as benign.

The local-only `reports/interim/data_quality_private_evidence.csv` contains exactly the four
event windows (three sessions before through three after each flagged date), with raw close,
adjusted close, volume, action fields, and same-day adjusted returns for the other universe
ETFs. It is git-ignored and must not be shared or published.

Owner decision: **Unresolved but retained market observations**. Four EFA/EEM observations were
not independently corroborated and remain documented as Class D. The owner accepts them in the
dataset without changing their classifications or deleting any observations.

## Yahoo terms and recommendation

Phase 0's yfinance note says it is unaffiliated, points users to Yahoo's terms, and describes
Yahoo Finance API use as intended for personal use. The owner now approves private,
non-commercial research. Raw Yahoo data must never be committed, redistributed, placed in a
shared repository, or published; all applicable Yahoo terms remain in force. Licensing is no
longer a blocker under these limits.

Recommendation after owner decision: **proceed with caveats**. Retain the four Class D
observations and disclose them in all Phase 2 baseline reports. No raw or adjusted price rows
are included in this committed report.
