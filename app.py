"""Flask web app: small UI plus REST endpoint POST /api/advise.

Run:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:5000

Without GEMINI_API_KEY set, the API runs in clearly labelled mock mode.
The core logic in harvestmind/ does not depend on Flask.
The page markup lives in INDEX_HTML below; CSS/JS are in static/.
"""

from harvestmind.service import advise

try:
    from flask import Flask, jsonify, render_template_string, request
except ImportError as exc:  # pragma: no cover - friendly setup message
    raise SystemExit(
        "Flask is not installed. Run: pip install -r requirements.txt\n"
        "Or use the CLI instead: python -m harvestmind.cli --help"
    ) from exc

app = Flask(__name__)

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HarvestMind - LLM Crop Harvest Advisor</title>
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <main>
    <h1>HarvestMind</h1>
    <p class="tagline">LLM crop harvest advisor grounded in a deterministic tool.
       Learning prototype with sample rules - not agronomic advice.</p>
    <form id="advise-form">
      <label>Crop <input name="crop" value="tomato" required maxlength="40"></label>
      <label>Maturity %
        <input name="maturity_percent" type="number" min="0" max="100" value="92" required>
      </label>
      <label>Soil moisture %
        <input name="soil_moisture_percent" type="number" min="0" max="100" value="55" required>
      </label>
      <label>Expected rain, next 3 days (mm)
        <input name="expected_rain_mm_next_3_days" type="number" min="0" max="500" value="35" required>
      </label>
      <label>Farmer message language
        <select name="language"><option>English</option><option>Tamil</option></select>
      </label>
      <button type="submit">Get harvest advice</button>
    </form>
    <section id="result" hidden>
      <p>Mode: <strong id="mode"></strong></p>
      <h2 id="summary"></h2>
      <p>Harvest window: <strong id="window"></strong></p>
      <h3>Actions</h3><ul id="actions"></ul>
      <h3>Risks</h3><ul id="risks"></ul>
      <h3>Farmer message</h3><p id="farmer-message"></p>
      <details><summary>Raw JSON (tool output + advice)</summary><pre id="raw"></pre></details>
    </section>
    <p id="error" role="alert"></p>
  </main>
  <script src="/static/app.js"></script>
</body>
</html>"""


@app.get("/")
def index():
    return render_template_string(INDEX_HTML)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "harvestmind"})


@app.post("/api/advise")
def api_advise():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Send a JSON object body."}), 400
    try:
        result = advise(payload)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
