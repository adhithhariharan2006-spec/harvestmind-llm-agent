"""JSON schema validation with repair-or-reject behaviour.

LLM output is untrusted. HarvestMind:
1. Parses JSON (tolerating accidental code fences).
2. Validates the fixed schema and grounding against the tool output.
3. Repairs small problems (missing fields, extra keys, a harvest window
   that contradicts the tool) using the deterministic mock fallback.
4. Rejects output that is not JSON at all by raising ValueError, so the
   caller can fall back to the mock explanation instead of showing junk.
"""

from __future__ import annotations

import json
from typing import Any

REQUIRED_KEYS = ("summary", "harvest_window", "actions", "risks", "farmer_message")


def parse_llm_json(text: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("LLM returned empty output")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM output is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("LLM output JSON must be an object")
    return parsed


def validate_advice(advice: Any, tool_output: dict[str, Any]) -> list[str]:
    """Return a list of problems; an empty list means valid and grounded."""
    problems: list[str] = []
    if not isinstance(advice, dict):
        return ["advice must be a JSON object"]

    for key in REQUIRED_KEYS:
        if key not in advice:
            problems.append(f"missing key: {key}")
    for key in advice:
        if key not in REQUIRED_KEYS:
            problems.append(f"unexpected key: {key}")

    for key in ("summary", "harvest_window", "farmer_message"):
        if key in advice and not (isinstance(advice[key], str) and advice[key].strip()):
            problems.append(f"{key} must be a non-empty string")
    for key in ("actions", "risks"):
        if key in advice:
            value = advice[key]
            if not isinstance(value, list) or not all(
                isinstance(item, str) and item.strip() for item in value
            ):
                problems.append(f"{key} must be a list of non-empty strings")

    # Grounding: the harvest window must match the tool exactly.
    if advice.get("harvest_window") != tool_output["harvest_window_label"]:
        problems.append(
            "harvest_window does not match the tool harvest_window_label "
            f"({tool_output['harvest_window_label']!r})"
        )
    return problems


def repair_advice(
    advice: dict[str, Any],
    tool_output: dict[str, Any],
    fallback: dict[str, Any],
) -> dict[str, Any]:
    """Repair small schema/grounding problems using the fallback values."""
    repaired: dict[str, Any] = {}
    for key in REQUIRED_KEYS:
        value = advice.get(key)
        if key in ("actions", "risks"):
            if isinstance(value, list) and value and all(
                isinstance(item, str) and item.strip() for item in value
            ):
                repaired[key] = [item.strip() for item in value]
            else:
                repaired[key] = list(fallback[key])
        else:
            if isinstance(value, str) and value.strip():
                repaired[key] = value.strip()
            else:
                repaired[key] = fallback[key]

    # Grounding repair: the tool always wins on the harvest window.
    repaired["harvest_window"] = tool_output["harvest_window_label"]
    return repaired
