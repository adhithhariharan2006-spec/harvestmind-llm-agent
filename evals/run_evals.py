"""Evaluation harness. Run from the project root: python evals/run_evals.py

Each case checks, in mock mode (no network, no API key):
- schema validity of the advice JSON,
- grounding: harvest window and maturity match the deterministic tool,
- risk-flag handling: expected flags appear in tool output and advice risks,
- expected readiness category and window label.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("GEMINI_API_KEY", None)

from harvestmind.service import advise
from harvestmind.validation import validate_advice


def main() -> int:
    cases = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
    passed = 0
    for case in cases:
        result = advise(case["input"])
        tool, advice = result["tool"], result["advice"]
        checks = {
            "mock mode": result["mode"] == "mock",
            "schema valid": validate_advice(advice, tool) == [],
            "window grounded": advice["harvest_window"] == tool["harvest_window_label"],
            "expected window": tool["harvest_window_label"] == case["expected_window_label"],
            "expected category": tool["readiness_category"] == case["expected_category"],
            "risk flags in tool": all(
                flag in tool["risk_flags"] for flag in case["expected_risk_flags"]
            ),
            "risk flags in advice": all(
                flag in advice["risks"] for flag in case["expected_risk_flags"]
            ),
        }
        failed = [name for name, ok in checks.items() if not ok]
        if failed:
            print(f"FAIL {case['name']}: {', '.join(failed)}")
        else:
            passed += 1
            print(f"PASS {case['name']}")
    print(f"\n{passed}/{len(cases)} eval cases passed")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
