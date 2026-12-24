/**
 * AlpineAlert — Resort Comparison Page Script
 * Owner: Roi Gisman
 * Feature IDs: F-2.11, F-2.12
 * API: POST /recommendations
 */
(function () {
  "use strict";

  const params = new URLSearchParams(window.location.search);
  const resortIds = (params.get("resort_ids") || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  function showMessage(text) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.hidden = !text;
  }

  function setDefaultDates() {
    const today = new Date();
    const end = new Date(today);
    end.setDate(today.getDate() + 3);
    document.getElementById("start-date").value = today.toISOString().slice(0, 10);
    document.getElementById("end-date").value = end.toISOString().slice(0, 10);
  }

  function renderResults(items) {
    const container = document.getElementById("comparison-results");
    container.innerHTML = "";

    if (!Array.isArray(items) || items.length === 0) {
      container.innerHTML = '<p class="text-muted">No comparison results available.</p>';
      return;
    }

    const bestId = items.find((i) => i.available && typeof i.score === "number")?.resort_id;

    items.forEach((rec) => {
      const card = document.createElement("article");
      card.className = "card";

      const isBest = bestId && rec.resort_id === bestId;
      const title = document.createElement("h3");
      title.textContent = isBest ? `${rec.resort_id} ★ Best Match` : rec.resort_id;

      const score = document.createElement("p");
      score.className = rec.available && typeof rec.score === "number" ? "badge" : "text-muted";
      score.textContent =
        rec.available && typeof rec.score === "number"
          ? `Score: ${Math.round(rec.score)} / 100`
          : "Unavailable";

      const snow = document.createElement("p");
      snow.textContent = `Fresh snow: ${typeof rec.fresh_snow_cm === "number" ? `${rec.fresh_snow_cm} cm` : "Unavailable"}`;

      const queue = document.createElement("p");
      queue.textContent = `Reported queue: ${typeof rec.queue_minutes === "number" ? `${rec.queue_minutes} min` : "Unknown"}`;

      const reason = document.createElement("p");
      reason.className = "text-muted";
      reason.textContent = rec.reason || "";

      const actions = document.createElement("div");
      actions.className = "actions";
      const link = document.createElement("a");
      link.href = `resort-details.html?resort_id=${encodeURIComponent(rec.resort_id)}`;
      link.className = "btn btn-secondary";
      link.textContent = "Details";
      actions.appendChild(link);

      card.appendChild(title);
      card.appendChild(score);
      card.appendChild(snow);
      card.appendChild(queue);
      card.appendChild(reason);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  async function runComparison() {
    if (resortIds.length === 0) {
      showMessage("No resorts selected. Go to Explore Resorts to select resorts.");
      return;
    }
    showMessage("");
    try {
      const data = await window.AlpineAlert.request("/recommendations", {
        method: "POST",
        body: {
          resort_ids: resortIds,
          start_date: document.getElementById("start-date").value,
          end_date: document.getElementById("end-date").value,
          trip_type: "PERSONAL",
        },
      });
      renderResults(data.items);
    } catch (err) {
      showMessage(err && err.message ? err.message : "Failed to compare resorts.");
    }
  }

  function init() {
    setDefaultDates();
    document.getElementById("compare-form").addEventListener("submit", (e) => {
      e.preventDefault();
      runComparison();
    });
    if (resortIds.length > 0) runComparison();
  }

  const ready = window.alpineReady || window.ucaReady;
  if (ready && typeof ready.then === "function") ready.then(init);
  else document.addEventListener("DOMContentLoaded", init);
})();