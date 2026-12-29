// Vanilla JS: submit the form to the REST endpoint and render the reply.
const form = document.getElementById("advise-form");

function fillList(id, items) {
  const list = document.getElementById(id);
  list.innerHTML = "";
  (items.length ? items : ["None flagged"]).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    list.appendChild(li);
  });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form).entries());
  ["maturity_percent", "soil_moisture_percent", "expected_rain_mm_next_3_days"]
    .forEach((key) => { data[key] = Number(data[key]); });

  const errorBox = document.getElementById("error");
  errorBox.textContent = "";
  try {
    const response = await fetch("/api/advise", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Request failed");

    document.getElementById("mode").textContent =
      result.mode === "mock" ? "mock (no API key set)" : result.mode;
    document.getElementById("summary").textContent = result.advice.summary;
    document.getElementById("window").textContent = result.advice.harvest_window;
    document.getElementById("farmer-message").textContent = result.advice.farmer_message;
    fillList("actions", result.advice.actions);
    fillList("risks", result.advice.risks);
    document.getElementById("raw").textContent = JSON.stringify(result, null, 2);
    document.getElementById("result").hidden = false;
  } catch (error) {
    errorBox.textContent = error.message;
  }
});
