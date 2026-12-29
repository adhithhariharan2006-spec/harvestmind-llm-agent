"""Prompt framework and context engineering for HarvestMind.

Design choices:
- A strict system prompt fixes the model's role: explain, never calculate.
- One few-shot example shows the exact JSON shape expected.
- Context is engineered down to only the trimmed inputs plus the
  deterministic tool output. No chat history, no unrelated data.
- The output schema is fixed, so validation can reject anything else.
"""

from __future__ import annotations

import json
from typing import Any

OUTPUT_SCHEMA = {
    "summary": "string",
    "harvest_window": "string (must copy the tool harvest_window_label exactly)",
    "actions": ["string"],
    "risks": ["string"],
    "farmer_message": "string (short message in the requested language)",
}

SYSTEM_PROMPT = """You are HarvestMind, an assistant that explains a deterministic
crop-harvest tool's output to a farmer in simple language.

Hard rules:
1. The tool output is the only source of truth. Never calculate, change,
   or contradict its readiness category, harvest window, days, percentages,
   or risk flags.
2. Copy harvest_window exactly from the tool's harvest_window_label.
3. Do not invent weather, prices, yields, diseases, or advice that is not
   supported by the tool output.
4. Write farmer_message in the language named in the tool output.
5. Reply with ONLY one JSON object matching the given schema.
   No markdown, no code fences, no extra keys, no explanation outside JSON.
6. This is a learning prototype with sample rules, not agronomic advice;
   keep the tone careful and practical."""

FEW_SHOT_EXAMPLE = {
    "tool_output": {
        "crop": "tomato",
        "language": "English",
        "readiness_category": "ready",
        "maturity_percent": 92.0,
        "days_until_ready": 0,
        "harvest_window_days": {"start": 0, "end": 3},
        "harvest_window_label": "today to day 3",
        "risk_flags": ["high_rain_expected", "harvest_before_heavy_rain"],
        "suggested_actions": [
            "Plan harvest inside the recommended window.",
            "Watch the 3-day rain forecast and protect harvested produce from rain.",
        ],
    },
    "expected_reply": {
        "summary": "Your tomato crop is ready at 92% maturity, and heavy rain is expected, so harvesting early in the window is safer.",
        "harvest_window": "today to day 3",
        "actions": [
            "Plan harvest inside the recommended window.",
            "Watch the 3-day rain forecast and protect harvested produce from rain.",
        ],
        "risks": ["high_rain_expected", "harvest_before_heavy_rain"],
        "farmer_message": "Your tomatoes are ready. Please harvest within today to day 3, before the heavy rain.",
    },
}


def build_context(tool_output: dict[str, Any]) -> dict[str, Any]:
    """Trim the tool output to only what the LLM needs to explain it."""
    return {
        "crop": tool_output["crop"],
        "language": tool_output["language"],
        "readiness_category": tool_output["readiness_category"],
        "maturity_percent": tool_output["maturity_percent"],
        "days_until_ready": tool_output["days_until_ready"],
        "harvest_window_days": tool_output["harvest_window_days"],
        "harvest_window_label": tool_output["harvest_window_label"],
        "risk_flags": tool_output["risk_flags"],
        "suggested_actions": tool_output["suggested_actions"],
    }


def build_prompt(tool_output: dict[str, Any]) -> dict[str, str]:
    """Return {'system': ..., 'user': ...} ready for any chat LLM API."""
    context = build_context(tool_output)
    user_prompt = (
        "Explain this tool output to the farmer.\n\n"
        f"Output schema (reply with only this JSON shape):\n"
        f"{json.dumps(OUTPUT_SCHEMA, indent=2)}\n\n"
        "Example:\n"
        f"Tool output: {json.dumps(FEW_SHOT_EXAMPLE['tool_output'])}\n"
        f"Correct reply: {json.dumps(FEW_SHOT_EXAMPLE['expected_reply'])}\n\n"
        "Now the real tool output:\n"
        f"{json.dumps(context, indent=2)}\n\n"
        "Reply with only the JSON object."
    )
    return {"system": SYSTEM_PROMPT, "user": user_prompt}
