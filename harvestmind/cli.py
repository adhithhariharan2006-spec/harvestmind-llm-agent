"""Command-line entry point. Works in mock mode with no API key.

Examples:
    python -m harvestmind.cli --crop tomato --maturity 92 --moisture 55 --rain 35
    python -m harvestmind.cli --input examples/sample_input.json
"""

from __future__ import annotations

import argparse
import json
import sys

from .service import advise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="HarvestMind crop harvest advisor")
    parser.add_argument("--input", help="Path to a JSON input file")
    parser.add_argument("--crop", default="tomato")
    parser.add_argument("--maturity", type=float, default=92)
    parser.add_argument("--moisture", type=float, default=55)
    parser.add_argument("--rain", type=float, default=35)
    parser.add_argument("--language", default="English", choices=["English", "Tamil"])
    args = parser.parse_args(argv)

    if args.input:
        with open(args.input, encoding="utf-8") as handle:
            payload = json.load(handle)
    else:
        payload = {
            "crop": args.crop,
            "maturity_percent": args.maturity,
            "soil_moisture_percent": args.moisture,
            "expected_rain_mm_next_3_days": args.rain,
            "language": args.language,
        }

    try:
        result = advise(payload)
    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
