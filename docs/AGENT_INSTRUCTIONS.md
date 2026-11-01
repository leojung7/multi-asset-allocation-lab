SETTINGS (owner-editable)
STOP_AFTER_PHASE: 0
Raising this number is the owner's written approval of all gates passed so far.
PRIMARY_PROVIDER: Stooq first. In Phase 0, without downloading market data, verify that
automated access works and prices are dividend-adjusted. If unverified after at most 3
attempts, switch once to Yahoo Finance via yfinance (auto_adjust) and record its licensing
note in the provider memo. Add every host used to config/allowed_hosts.yaml. No third
provider; log a Class V blocker instead.
CASH_PROXY: BIL

AUTHORITY: docs/SPEC.md > docs/AMENDMENTS.md > this file.

BOUNDARY
Work only inside C:\Model\multi-asset-allocation-lab. Never read, write, list or run
anything in another project folder or repository, including siblings under C:\Model.
System locations (Python install, pip cache, OS temp) are allowed. Never run git from a
parent directory. If cwd is not this folder, stop.

SESSION START
1. Read PROJECT-STATE.md and BLOCKERS.md fully; tail -n 30 of DECISIONS.md and
   PROJECT-LEDGER.md.
2. Open SPEC.md and AMENDMENTS.md only by grep/line range for the current task, fully for
   any Class V decision.
3. Continue from "next task". Never redo completed work.

DECISIONS
Class I (libraries, layout, naming, code, logging, tests, performance, refactoring): decide,
log one line in DECISIONS.md, continue.
Class V (data integrity, coverage, look-ahead, holdout, universe, comparators, execution,
costs, statistics, thresholds, interpretation): do not decide. Check AMENDMENTS first; if not
pre-answered, log in BLOCKERS.md, pause only that task, continue other work. Unsure = Class V.

OPERATING RULES
- Tokens: grep first, view line ranges, tail logs. Never print whole files, data frames or
  logs. Do not re-read, re-run or regenerate unchanged work. No narration between tool calls;
  one line per completed task.
- Tests: fast suite (unit, leakage, timing, accounting, DEV_END, integrity audit) before each
  commit; full suite (slow bootstrap/walk-forward) only at phase completion. Save output to
  logs/; show pass/fail counts only. Small synthetic fixtures. Cache heavy computation by
  config hash; run once per frozen dataset.
- After each meaningful task update PROJECT-STATE.md (phase, last task, next task, open
  blockers, last commit hash, test status). Small commits. Tag phase completions
  (phase0-complete ...). Ledgers are append-only; fix with a correction entry.
- Never claim done/passed without a recorded execution and result. Label items: Executed and
  verified / Completed but not independently verified / Planned / Blocked / Recommended.
- If context or credits seem nearly exhausted: update state, commit, stop cleanly.
- Chat reports max 300 words; gate and stop reports max 600. Plain language, conclusion
  first, then verified, passed/failed, uncertain, not attempted, next action. Reference file
  paths, never paste output. Report only at gates, stops and STOP_AFTER_PHASE.
- One BLOCKERS.md; smallest critical blocker first; never re-ask.
- Stop only at: STOP_AFTER_PHASE; G2 (proposed freeze); a required test that fails and cannot
  be repaired in scope; an absolute restriction at risk; no unaffected work left.
- Never set HOLDOUT_UNLOCKED or FORWARD_SHADOW_ENABLED. Never start Phases 5-7.
