# Phase 0 provider assessment

Assessment date: 2026-10-31. No market-price data was downloaded, stored, inspected, or
ingested. Stooq was the configured first choice; three checks did not verify automated
historical-price access or dividend adjustment, so the pre-approved one-time fallback is
selected: Yahoo Finance through `yfinance` with `auto_adjust=True`. No Yahoo Finance
connectivity or data request was made in Phase 0.

## Stooq checks

| Attempt | Request | Result | Market data body |
|---|---|---|---|
| 1 | GET `https://stooq.com/` | Returned a JavaScript browser-verification challenge. | No |
| 2 | HEAD `https://stooq.com/q/d/l/?s=spy.us&i=d` | HTTP 200, `text/html` rather than a CSV response. The body was not requested. | No |
| 3 | GET `https://stooq.com/db/h/` | Returned the same JavaScript browser-verification challenge; no adjustment documentation could be inspected. | No |

Automated access to price data and dividend-adjustment semantics therefore remain unverified
for Stooq. It is not used as a fallback or secondary source.

## Selected provider and limitations

- Provider: Yahoo Finance via the public `yfinance` Python library; `auto_adjust=True`.
- Static verification: the inspected `yfinance` `auto_adjust` implementation scales Open,
  High, and Low by `Adj Close / Close`, then uses `Adj Close` as the adjusted Close. The
  provider data itself was not requested. Dividend and split treatment, coverage, first-valid
  dates, and rate limits must be validated on development-only data in Phase 1 before any
  dataset is accepted.
- Licensing note: the yfinance project says it is an unaffiliated open-source tool, directs
  users to Yahoo's terms for rights to downloaded data, and states Yahoo Finance API use is
  intended for personal use only. On 2026-10-31 the owner approved private, non-commercial
  research. Raw Yahoo data must never be committed, redistributed, included in a shared
  repository, or published. The owner decision resolves the study's permitted-use gate only
  within those limits; all other applicable Yahoo terms still apply.
- Cost: no paid service or entitlement is authorized. Free access is not a grant of data
  redistribution rights.
- Stooq's terms and adjustment documentation were inaccessible during its browser-verification
  challenge; it is not an available independent comparison source.
- Hosts approved for later provider use are listed in `config/allowed_hosts.yaml`. Yahoo
  hosts were not contacted during this assessment.
- This provider choice is single-source. Phase 1 verified the data pipeline and adjustment
  behavior against Yahoo's unadjusted and adjusted fields; no independent provider comparison
  was made.

No third provider is approved. Any unresolved access, adjustment, or coverage issue must be
recorded as a blocker rather than worked around.
