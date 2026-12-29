"""Deterministic harvest-readiness tool.

This module is the source of truth for every number in HarvestMind.
The LLM only explains this tool's output; it never calculates or
overrides readiness, harvest-window days, or risk flags.

The rules below are transparent sample rules for a learning project.
They are NOT agronomic advice.
"""

from __future__ import annotations

import math
from typing import Any

# Sample maturity gain per day (percentage points) by crop.
# Unknown crops fall back to the "default" rate.
CROP_MATURITY_RATE_PER_DAY = {
    "tomato": 4.0,
    "banana": 2.0,
    "paddy": 2.5,
    "rice": 2.5,
    "mango": 1.5,
    "default": 3.0,
}

READY_THRESHOLD = 90.0
SUPPORTED_LANGUAGES = ("English", "Tamil")


def _require_number(name: str, value: Any, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {type(value).__name__}")
    number = float(value)
    if not (low <= number <= high):
        raise ValueError(f"{name} must be between {low} and {high}, got {number}")
    return number


def normalise_input(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate and trim user input before it reaches the tool or LLM."""
    if not isinstance(raw, dict):
        raise ValueError("input must be a JSON object")

    crop = str(raw.get("crop", "")).strip().lower()
    if not crop:
        raise ValueError("crop is required")
    if len(crop) > 40:
        raise ValueError("crop name is too long")

    language = str(raw.get("language", "English")).strip().title()
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"language must be one of {SUPPORTED_LANGUAGES}")

    return {
        "crop": crop,
        "maturity_percent": _require_number(
            "maturity_percent", raw.get("maturity_percent"), 0, 100
        ),
        "soil_moisture_percent": _require_number(
            "soil_moisture_percent", raw.get("soil_moisture_percent"), 0, 100
        ),
        "expected_rain_mm_next_3_days": _require_number(
            "expected_rain_mm_next_3_days",
            raw.get("expected_rain_mm_next_3_days"),
            0,
            500,
        ),
        "language": language,
    }


def _category(maturity: float) -> str:
    if maturity < 60:
        return "not_ready"
    if maturity < 80:
        return "approaching"
    if maturity < READY_THRESHOLD:
        return "nearly_ready"
    if maturity <= 97:
        return "ready"
    return "harvest_now_overripe_risk"


def assess_harvest(raw: dict[str, Any]) -> dict[str, Any]:
    """Compute readiness, harvest window and risk flags from sample rules."""
    data = normalise_input(raw)
    crop = data["crop"]
    maturity = data["maturity_percent"]
    moisture = data["soil_moisture_percent"]
    rain = data["expected_rain_mm_next_3_days"]

    rate = CROP_MATURITY_RATE_PER_DAY.get(
        crop, CROP_MATURITY_RATE_PER_DAY["default"]
    )
    if maturity >= READY_THRESHOLD:
        days_until_ready = 0
    else:
        days_until_ready = math.ceil((READY_THRESHOLD - maturity) / rate)

    category = _category(maturity)

    # Harvest window: [start_day, end_day] counted from today (day 0).
    if category == "harvest_now_overripe_risk":
        window_start, window_end = 0, 1
    elif category == "ready":
        window_start, window_end = 0, 3
    elif category == "nearly_ready":
        window_start, window_end = days_until_ready, days_until_ready + 4
    elif category == "approaching":
        window_start, window_end = days_until_ready, days_until_ready + 5
    else:  # not_ready
        window_start, window_end = days_until_ready, days_until_ready + 7

    if window_start == 0 and window_end == 0:
        window_label = "today"
    elif window_start == 0:
        window_label = f"today to day {window_end}"
    else:
        window_label = f"day {window_start} to day {window_end} from today"

    risk_flags: list[str] = []
    if maturity >= 97:
        risk_flags.append("overripe_risk")
    if maturity < 60:
        risk_flags.append("immature_crop")
    if rain >= 30:
        risk_flags.append("high_rain_expected")
    elif rain >= 15:
        risk_flags.append("moderate_rain_expected")
    if moisture < 25:
        risk_flags.append("low_soil_moisture")
    if moisture > 75:
        risk_flags.append("waterlogged_soil_risk")
    if rain >= 30 and category in ("ready", "harvest_now_overripe_risk"):
        risk_flags.append("harvest_before_heavy_rain")

    actions: list[str] = []
    if category == "harvest_now_overripe_risk":
        actions.append("Harvest as soon as possible to limit overripe loss.")
    elif category == "ready":
        actions.append("Plan harvest inside the recommended window.")
    elif category == "nearly_ready":
        actions.append("Check maturity again in 1-2 days before harvesting.")
    else:
        actions.append("Wait and re-check maturity before planning harvest.")
    if "high_rain_expected" in risk_flags:
        actions.append("Watch the 3-day rain forecast and protect harvested produce from rain.")
    if "low_soil_moisture" in risk_flags:
        actions.append("Check irrigation; soil moisture is low in the sample rules.")
    if "waterlogged_soil_risk" in risk_flags:
        actions.append("Check field drainage before moving machinery or labour in.")

    return {
        "crop": crop,
        "language": data["language"],
        "inputs": data,
        "readiness_category": category,
        "maturity_percent": maturity,
        "days_until_ready": days_until_ready,
        "harvest_window_days": {"start": window_start, "end": window_end},
        "harvest_window_label": window_label,
        "risk_flags": risk_flags,
        "suggested_actions": actions,
        "rule_note": "Sample deterministic rules for learning; not agronomic advice.",
    }
