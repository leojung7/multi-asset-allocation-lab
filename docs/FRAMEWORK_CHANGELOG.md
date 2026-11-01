# Framework Changelog

## 2026-11-01

- Added Exposure-Matched Benchmark Validation following the OPTION_AC_V1
  validation project.
- Purpose: determine whether timing adds value beyond average exposure, with a
  paired stationary bootstrap and reproducible confidence intervals.
- Classified as a supplemental validation module, not a mandatory development
  gate. A result that does not establish a timing edge does not invalidate a
  strategy's other potential benefits.
- Added a configuration-driven study validation runner and report archive
  structure; failed studies must be retained under the archival policy.
