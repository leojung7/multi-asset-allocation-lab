# Study Archival Policy

Every study outcome is retained, whether it passes or fails validation.

- **PASS:** eligible for future consideration; this is not automatic approval
  to advance, access holdout data, or deploy.
- **FAIL:** archive the study. Do not delete it, its inputs, or its validation
  record.
- A caveat or inconclusive supplemental metric is documented and interpreted
  under the study's owner-approved preregistration; it is not silently
  converted into a gate.

Retain at minimum:

- the hypothesis and owner-approved configuration/preregistration;
- validation manifest and every generated report;
- validation results, input hashes, and reproducibility settings;
- failure reasons, caveats, and the final decision.

Each run receives its own immutable directory under `validation/`. The runner
refuses to overwrite an existing study directory. Corrected or repeated
validation requires a new version/configuration and a separate archive
directory, with the relationship recorded in the study decision log.

The archive must not contain restricted raw vendor data. Retain permitted
provenance and hashes, and follow the applicable data license and study policy.
