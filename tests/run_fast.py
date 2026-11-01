from __future__ import annotations

from datetime import datetime
import io
import json
import unittest

from tests.integrity_audit import ROOT, run_integrity_audit

LOGS = ROOT / "logs"
RESULT_PATH = LOGS / "fast-test-result.json"


def _write_result(result: dict[str, object]) -> None:
    RESULT_PATH.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"),
        pattern="test_*.py",
        top_level_dir=str(ROOT),
    )
    details = io.StringIO()
    test_result = unittest.TextTestRunner(stream=details, verbosity=2).run(suite)
    (LOGS / "fast-tests.log").write_text(details.getvalue(), encoding="utf-8")
    summary: dict[str, object] = {
        "command": "python -m tests.run_fast",
        "executed_at": datetime.now().astimezone().isoformat(),
        "tests_run": test_result.testsRun,
        "failed": len(test_result.failures),
        "errors": len(test_result.errors),
        "test_status": "passed" if test_result.wasSuccessful() else "failed",
        "audit_status": "pending",
    }
    _write_result(summary)

    config = json.loads((ROOT / "config/framework_policy.json").read_text(encoding="utf-8"))
    policy = {
        **config["integrity"],
        **config["date_policy"],
    }
    audit_errors = run_integrity_audit(ROOT, policy)
    summary["audit_status"] = "passed" if not audit_errors else "failed"
    summary["audit_errors"] = audit_errors
    _write_result(summary)

    failed = int(summary["failed"]) + int(summary["errors"])
    audit_state = str(summary["audit_status"]).upper()
    print(
        f"fast tests: run={test_result.testsRun} passed={test_result.testsRun - failed} "
        f"failed={failed}; integrity audit: {audit_state}"
    )
    return 0 if test_result.wasSuccessful() and not audit_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
