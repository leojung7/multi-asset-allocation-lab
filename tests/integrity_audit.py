from __future__ import annotations

import json
from pathlib import Path

from src.framework.integrity import run_integrity_audit

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    config = json.loads((ROOT / "config/framework_policy.json").read_text(encoding="utf-8"))
    policy = {
        **config["integrity"],
        **config["date_policy"],
    }
    errors = run_integrity_audit(ROOT, policy)
    if errors:
        print(f"integrity audit: FAIL errors={len(errors)}")
        return 1
    print("integrity audit: PASS errors=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
