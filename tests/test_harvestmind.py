"""Unit tests. Run from the project root: python -m unittest discover -s tests -v

No network and no API key needed: tests force mock mode.
"""

import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("GEMINI_API_KEY", None)

from harvestmind.llm import mock_advice
from harvestmind.prompt import build_context, build_prompt
from harvestmind.service import advise
from harvestmind.tool import assess_harvest
from harvestmind.validation import parse_llm_json, repair_advice, validate_advice

READY_TOMATO = {
    "crop": "tomato",
    "maturity_percent": 92,
    "soil_moisture_percent": 55,
    "expected_rain_mm_next_3_days": 35,
    "language": "English",
}


class TestDeterministicTool(unittest.TestCase):
    def test_ready_crop_window_and_rain_risks(self):
        tool = assess_harvest(READY_TOMATO)
        self.assertEqual(tool["readiness_category"], "ready")
        self.assertEqual(tool["days_until_ready"], 0)
        self.assertEqual(tool["harvest_window_days"], {"start": 0, "end": 3})
        self.assertEqual(tool["harvest_window_label"], "today to day 3")
        self.assertIn("high_rain_expected", tool["risk_flags"])
        self.assertIn("harvest_before_heavy_rain", tool["risk_flags"])

    def test_immature_crop_waits(self):
        tool = assess_harvest({**READY_TOMATO, "maturity_percent": 50,
                                "expected_rain_mm_next_3_days": 0})
        self.assertEqual(tool["readiness_category"], "not_ready")
        # (90 - 50) / 4.0 per day = 10 days for tomato sample rate.
        self.assertEqual(tool["days_until_ready"], 10)
        self.assertIn("immature_crop", tool["risk_flags"])

    def test_overripe_and_soil_risks(self):
        tool = assess_harvest({**READY_TOMATO, "maturity_percent": 99,
                                "soil_moisture_percent": 10,
                                "expected_rain_mm_next_3_days": 0})
        self.assertEqual(tool["readiness_category"], "harvest_now_overripe_risk")
        self.assertIn("overripe_risk", tool["risk_flags"])
        self.assertIn("low_soil_moisture", tool["risk_flags"])

    def test_invalid_input_rejected(self):
        with self.assertRaises(ValueError):
            assess_harvest({**READY_TOMATO, "maturity_percent": 140})
        with self.assertRaises(ValueError):
            assess_harvest({**READY_TOMATO, "language": "Hindi"})
        with self.assertRaises(ValueError):
            assess_harvest({**READY_TOMATO, "crop": "  "})


class TestPromptGrounding(unittest.TestCase):
    def test_prompt_contains_tool_numbers_schema_and_few_shot(self):
        tool = assess_harvest(READY_TOMATO)
        prompt = build_prompt(tool)
        self.assertIn("only source of truth", prompt["system"])
        self.assertIn("today to day 3", prompt["user"])
        self.assertIn("farmer_message", prompt["user"])
        self.assertIn("Correct reply", prompt["user"])  # few-shot example

    def test_context_is_trimmed(self):
        tool = assess_harvest(READY_TOMATO)
        context = build_context(tool)
        self.assertNotIn("inputs", context)
        self.assertNotIn("rule_note", context)
        self.assertEqual(context["harvest_window_label"], "today to day 3")


class TestValidation(unittest.TestCase):
    def test_mock_advice_is_valid_and_grounded(self):
        tool = assess_harvest(READY_TOMATO)
        self.assertEqual(validate_advice(mock_advice(tool), tool), [])

    def test_contradictory_window_is_flagged_and_repaired(self):
        tool = assess_harvest(READY_TOMATO)
        bad = {**mock_advice(tool), "harvest_window": "day 20 to day 25"}
        problems = validate_advice(bad, tool)
        self.assertTrue(any("harvest_window" in p for p in problems))
        repaired = repair_advice(bad, tool, mock_advice(tool))
        self.assertEqual(repaired["harvest_window"], "today to day 3")
        self.assertEqual(validate_advice(repaired, tool), [])

    def test_missing_and_extra_keys_repaired(self):
        tool = assess_harvest(READY_TOMATO)
        bad = {"summary": "Ready.", "surprise": True}
        repaired = repair_advice(bad, tool, mock_advice(tool))
        self.assertEqual(validate_advice(repaired, tool), [])

    def test_non_json_rejected_and_fences_tolerated(self):
        with self.assertRaises(ValueError):
            parse_llm_json("Sure! Here is your advice...")
        parsed = parse_llm_json('```json\n{"summary": "ok"}\n```')
        self.assertEqual(parsed, {"summary": "ok"})


class TestMockEndToEnd(unittest.TestCase):
    def test_mock_mode_labelled_and_numbers_preserved(self):
        result = advise(READY_TOMATO)
        self.assertEqual(result["mode"], "mock")
        self.assertEqual(result["advice"]["harvest_window"],
                         result["tool"]["harvest_window_label"])
        self.assertIn("92", result["advice"]["summary"])
        json.dumps(result)  # must stay JSON-serialisable for the API

    def test_tamil_farmer_message(self):
        result = advise({**READY_TOMATO, "language": "Tamil"})
        self.assertEqual(result["mode"], "mock")
        self.assertIn("அறுவடை", result["advice"]["farmer_message"])
        self.assertEqual(result["advice"]["harvest_window"], "today to day 3")


if __name__ == "__main__":
    unittest.main()
