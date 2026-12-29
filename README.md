# HarvestMind — LLM Crop Harvest Advisor

A small full-stack Python project that turns crop maturity, soil moisture and
expected rain into a harvest-readiness explanation, where a deterministic tool
computes every number and an LLM (or a labelled mock) only explains the result
in simple English or Tamil.

> **Honest note before you claim this project:** run it yourself first, change
> an example input, break something and fix it, and make sure you can explain
> every part below in your own words. Interviewers will ask. Do not claim
> React, mobile, cloud deployment, accuracy numbers, or real farmer usage —
> none of that is in this project.

## Architecture flow

```text
User input (web UI / CLI / REST)
        |
        v
Deterministic tool (harvestmind/tool.py)
  readiness category, harvest window days, risk flags, suggested actions
        |
        v
Prompt + context engineering (harvestmind/prompt.py)
  strict system prompt + few-shot example + trimmed tool output only
        |
        v
LLM layer (harvestmind/llm.py)
  mock template by default, or Gemini when GEMINI_API_KEY is set
        |
        v
JSON validation (harvestmind/validation.py)
  fixed schema, grounding check, repair-or-reject
        |
        v
Web UI / REST API / CLI output  { mode, tool, advice }
```

The key idea: **the LLM never calculates.** Readiness, harvest-window days and
risk flags come from transparent rules in `tool.py`. The LLM's only job is to
explain that output as fixed-schema JSON. If the LLM contradicts the tool, the
validation layer repairs the answer so the tool always wins.

## What it does

Input:

```json
{
  "crop": "tomato",
  "maturity_percent": 92,
  "soil_moisture_percent": 55,
  "expected_rain_mm_next_3_days": 35,
  "language": "English"
}
```

Output advice always matches this schema:

```json
{
  "summary": "string",
  "harvest_window": "string, copied exactly from the tool",
  "actions": ["string"],
  "risks": ["string"],
  "farmer_message": "string, in English or Tamil"
}
```

The full response also includes `mode` (`mock`, `gemini`, or `mock_fallback`)
and the raw `tool` output, so anyone can audit where the numbers came from.

## Setup and run

Requires Python 3.10+. Core logic, CLI, tests and evals use only the standard
library. Flask is needed only for the web UI / REST API.

### Mock mode (default, no API key, no network)

```bash
python -m harvestmind.cli --crop tomato --maturity 92 --moisture 55 --rain 35
python -m harvestmind.cli --input examples/sample_input.json
python -m harvestmind.cli --crop mango --maturity 99 --moisture 85 --rain 5 --language Tamil
```

Every mock response is labelled `"mode": "mock"`.

### Web UI + REST API

```bash
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:5000
```

REST endpoint:

```bash
curl -X POST http://127.0.0.1:5000/api/advise \
  -H "Content-Type: application/json" \
  -d @examples/sample_input.json
```

### Real Gemini mode (your own key)

```bash
export GEMINI_API_KEY="your-own-key"   # never commit this; .env is gitignored
python -m harvestmind.cli --input examples/sample_input.json
# response mode becomes "gemini"
```

See `.env.example`. If the Gemini call fails or returns unusable output, the
app falls back to the mock explanation and labels it `mock_fallback` with a
warning — it never silently pretends the LLM answered.

### Tests and evals

```bash
python -m unittest discover -s tests -v
python evals/run_evals.py
```

## Project structure

```text
app.py                  Flask web UI + POST /api/advise (page markup inline)
harvestmind/
  tool.py               Deterministic readiness/window/risk rules (source of truth)
  prompt.py             System prompt, few-shot example, context trimming, schema
  llm.py                Mock explainer + optional Gemini call (stdlib HTTP)
  validation.py         JSON parsing, schema + grounding validation, repair
  service.py            Orchestration: tool -> LLM/mock -> validation -> output
  cli.py                Command-line entry point (mock mode works offline)
static/app.js           Vanilla JS form handling and rendering
static/style.css        Page styling
tests/                  unittest suite (tool, prompt, validation, mock end-to-end)
evals/                  4 eval cases + harness (schema, grounding, risk flags)
examples/               Sample input JSON and sample mock output
requirements.txt        Flask only, for the web layer
.env.example            GEMINI_API_KEY placeholder (no real key)
```

## Design choices

- **Tool first, LLM second.** Numbers that matter (harvest window, risk flags)
  are computed by testable rules, not generated text. This is the standard
  pattern for grounded LLM features: retrieve/compute facts, then let the
  model phrase them.
- **Fixed JSON schema.** The API/UI can rely on the shape; anything else is
  repaired or rejected instead of being shown to the user.
- **Mock by default.** The project runs, tests and demos with no key and no
  network, and mock output is always labelled so nobody mistakes template
  text for a real LLM answer.
- **Minimal dependencies.** Standard library everywhere except Flask for the
  web layer. The Gemini call uses `urllib`, not an SDK.
- **English/Tamil farmer message.** The final message can be in Tamil, which
  matters for the farmers this kind of tool would actually serve.
- **Connection to prior work.** This extends a crop-maturity computer-vision
  idea: a vision model could one day supply `maturity_percent`, and this
  project is the decision + explanation layer on top of that number.

## Limitations

- The crop rules (maturity rates, thresholds, rain/moisture cut-offs) are
  **sample rules for learning, not agronomic advice.** Real advice needs
  crop-, region- and season-specific expertise and real weather data.
- No live weather API, database, authentication, or deployment is included.
- The Tamil message is a simple template in mock mode; real Gemini output
  quality in Tamil should be checked by a fluent speaker.
- Only English and Tamil are supported, and only a few crops have specific
  maturity rates (others use a default rate).

## Interview prep — read this before applying

### How to explain each part

**Prompt framework** (`prompt.py`): "I use a strict system prompt that fixes
the model's role — explain, never calculate — plus one few-shot example that
shows the exact JSON reply shape, and I require JSON-only output with a fixed
schema. Low temperature (0.2) keeps the phrasing stable."

**Context engineering** (`build_context`): "I don't dump everything into the
prompt. I trim the tool output down to only the fields the model needs to
explain — category, maturity, window, risk flags, actions, language. Less
irrelevant context means fewer chances to hallucinate and a cheaper call."

**Tool grounding** (`tool.py` + validation): "The deterministic tool is the
source of truth. The prompt tells the model to copy the harvest window
exactly, and after the reply I programmatically check that it did. If the
model invents a different window, my repair logic overwrites it with the
tool's value. The LLM literally cannot change the numbers in the final
output."

**Validation** (`validation.py`): "LLM output is untrusted input. I parse the
JSON (tolerating code fences), validate required keys and types, check
grounding, repair small problems from a deterministic fallback, and reject
non-JSON entirely so the caller falls back to the mock instead of showing
junk."

**Evaluations** (`evals/`): "I have 4 eval cases covering ready/immature/
overripe/nearly-ready crops, rain and soil risks, and Tamil output. Each case
checks schema validity, that the window matches the tool, and that expected
risk flags survive into the final advice. Evals run in mock mode so they're
fast, free and deterministic; with a real key I'd add cases scoring the actual
Gemini phrasing."

**Mock mode**: "Without an API key the app uses a deterministic template and
labels the response `mock`. That makes the project demoable and testable
offline, and honest about what generated the text."

### Likely interview questions

1. Why not let the LLM decide the harvest window directly?
   *Because generated numbers aren't testable or trustworthy; rules are. The
   LLM is good at phrasing, bad at being a calculator of record.*
2. What happens if Gemini returns invalid JSON or times out?
   *Parse/validation failure or a network error triggers `mock_fallback` with
   a warning field; the user still gets grounded advice.*
3. How would you add live weather data?
   *Call a weather API in the tool layer, feed expected rain into the same
   deterministic rules, keep the LLM prompt unchanged.*
4. How would you connect your crop-maturity vision model?
   *The vision model outputs `maturity_percent`; HarvestMind consumes it as
   one input. That separation keeps each part testable.*
5. How would you scale this: database, auth, deployment?
   *Honest answer: not built yet. Next steps would be storing farmer/crop
   records in MySQL, adding auth, and deploying the Flask app behind a real
   server — and saying clearly that these are next steps, not done work.*
6. Why Flask and vanilla JS instead of React?
   *To keep the project small and dependency-light while learning the LLM
   layer; the REST API shape (`POST /api/advise`) is what a React frontend
   would consume later.*

### One-line description for an application form

> HarvestMind: a full-stack Python/Flask LLM app where a deterministic tool
> computes crop harvest readiness and risk flags, and an LLM (Gemini, with a
> labelled mock mode) explains the result as validated JSON in English or
> Tamil — with unit tests and an evaluation harness for schema validity and
> grounding.
