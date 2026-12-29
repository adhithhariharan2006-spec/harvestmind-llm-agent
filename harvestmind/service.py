"""Orchestration: input -> tool -> prompt/LLM or mock -> validation -> output."""

from __future__ import annotations

import os
from typing import Any

from .llm import gemini_advice_text, mock_advice
from .tool import assess_harvest
from .validation import parse_llm_json, repair_advice, validate_advice


def advise(raw_input: dict[str, Any]) -> dict[str, Any]:
    """Return {'mode', 'tool', 'advice'} for one harvest question.

    mode is 'mock' when no GEMINI_API_KEY is set (the default),
    'gemini' when the real LLM answered and validated/repaired cleanly,
    and 'mock_fallback' when a real call was attempted but failed or
    returned unusable output. The mode is always reported honestly.
    """
    tool_output = assess_harvest(raw_input)
    fallback = mock_advice(tool_output)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {"mode": "mock", "tool": tool_output, "advice": fallback}

    try:
        raw_text = gemini_advice_text(tool_output, api_key)
        parsed = parse_llm_json(raw_text)
    except (RuntimeError, ValueError) as exc:
        return {
            "mode": "mock_fallback",
            "warning": f"Real LLM call failed, showing mock output instead: {exc}",
            "tool": tool_output,
            "advice": fallback,
        }

    problems = validate_advice(parsed, tool_output)
    advice = repair_advice(parsed, tool_output, fallback) if problems else parsed
    result: dict[str, Any] = {"mode": "gemini", "tool": tool_output, "advice": advice}
    if problems:
        result["validation_repairs"] = problems
    return result
