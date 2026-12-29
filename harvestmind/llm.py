"""LLM layer: deterministic mock by default, optional Gemini via stdlib HTTP.

Mock mode needs no network and no API key, and is always labelled.
Real mode activates only when GEMINI_API_KEY is set in the environment.
Never hard-code a key in this file.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from .prompt import build_prompt

CATEGORY_TEXT = {
    "not_ready": "is not ready for harvest yet",
    "approaching": "is approaching harvest readiness",
    "nearly_ready": "is nearly ready for harvest",
    "ready": "is ready for harvest",
    "harvest_now_overripe_risk": "should be harvested now because overripe risk is high",
}

CATEGORY_TEXT_TAMIL = {
    "not_ready": "இன்னும் அறுவடைக்கு தயாராகவில்லை",
    "approaching": "அறுவடை தயார்நிலையை நெருங்குகிறது",
    "nearly_ready": "அறுவடைக்கு கிட்டத்தட்ட தயாராக உள்ளது",
    "ready": "அறுவடைக்கு தயாராக உள்ளது",
    "harvest_now_overripe_risk": "அதிக பழுத்த ஆபத்து இருப்பதால் இப்போதே அறுவடை செய்ய வேண்டும்",
}


def mock_advice(tool_output: dict[str, Any]) -> dict[str, Any]:
    """Deterministic template explanation, grounded in the tool output."""
    crop = tool_output["crop"]
    category = tool_output["readiness_category"]
    maturity = tool_output["maturity_percent"]
    window = tool_output["harvest_window_label"]
    risks = list(tool_output["risk_flags"])

    summary = (
        f"Your {crop} crop {CATEGORY_TEXT[category]} at {maturity:g}% maturity. "
        f"Recommended harvest window: {window}."
    )
    if risks:
        summary += f" Risk flags: {', '.join(risks)}."

    if tool_output["language"] == "Tamil":
        farmer_message = (
            f"உங்கள் {crop} பயிர் {CATEGORY_TEXT_TAMIL[category]}. "
            f"முதிர்ச்சி {maturity:g}%. அறுவடை காலம்: {window}."
        )
    else:
        farmer_message = (
            f"Your {crop} crop {CATEGORY_TEXT[category]}. "
            f"Maturity is {maturity:g}%. Harvest window: {window}."
        )

    return {
        "summary": summary,
        "harvest_window": window,
        "actions": list(tool_output["suggested_actions"]),
        "risks": risks,
        "farmer_message": farmer_message,
    }


def gemini_advice_text(tool_output: dict[str, Any], api_key: str) -> str:
    """Call Gemini with stdlib HTTP and return the raw model text."""
    model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    prompt = build_prompt(tool_output)
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": prompt["system"]}]},
        "contents": [{"role": "user", "parts": [{"text": prompt["user"]}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Gemini request failed: {exc}") from exc

    try:
        return body["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Gemini response shape: {body!r}") from exc
