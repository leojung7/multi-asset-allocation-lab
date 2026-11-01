# Measurement and forward-shadow design

Status: design only. No scheduler, live provider, or forward-shadow process is enabled.

## Architecture

1. A provider adapter returns only bounded daily observations. Development replay and tests
   use a mock adapter; any later provider remains disabled until owner authorization.
2. A point-in-time validator rejects observations later than the decision timestamp and
   records missing inputs without backfilling revised history.
3. The decision runner receives only the frozen strategy configuration and data available
   as of that decision. It emits target weights and an input snapshot hash.
4. An append-only ledger records the decision, execution, costs, and resulting portfolio
   state. Corrections are new linked records, never edits to prior records.
5. An audit process verifies hashes, chronology, configuration identity, and the registered
   execution convention before any report is produced.

## Record model

Each decision record includes study and candidate IDs; source commit; configuration and
dataset hashes; decision timestamp; known-through timestamp; input snapshot hash; target
weights; execution date; executed weights; turnover; cost assumptions and charged costs;
and the prior ledger-record hash. Each daily portfolio record includes its date, holdings,
cash, gross and net return, costs, and decision-record reference. Provider provenance is
stored separately and linked by dataset hash.

## Validation plan

- Replay development data through a mock provider and prove that a later-data perturbation
  cannot change an earlier decision.
- Reject any input with a timestamp after its decision time or after DEV_END.
- Verify that missing inputs remain missing and that subsequent vendor revisions do not
  backfill an existing decision record.
- Verify append-only behavior, hash-chain integrity, and rejection of duplicate record IDs.
- Recompute weights, execution lag, turnover, and costs independently against the registered
  convention; test costs at the configured base and sensitivity levels.
- Confirm every record is tied to the approved source commit, configuration hash, dataset
  hash, and cost assumptions.
- Test boundary behavior with synthetic data only. Do not schedule, activate, or make a
  real-provider call that can return data after 2020-12-31.
