/**
 * AlpineAlert — Recommendations Page Script
 * Owner: Roi Gisman
 * Feature IDs: F-2.15, F-2.16
 * API: POST /recommendations
 */
(function () {
  "use strict";

  function showMessage(text) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.hidden = !text;
  }

  function renderResults(items, startDate, endDate) {
    const container = document.getElementById("rec-results");
    container.innerHTML = "";

    if (!Array.isArray(items) || items.length === 0) {
      container.innerHTML = '<p class="text-muted">No recommendations available.</p>';
      return;
    }

    items.forEach((rec) => {
      const card = document.createElement("article");
      card.className = "card";

      const title = document.createElement("h3");
      title.textContent = rec.resort_id;

      const badge = document.createElement("p");
      const hasScore = rec.available && typeof rec.score === "number";
      badge.className = hasScore ? "badge" : "text-muted";
      badge.textContent = hasScore ? `Score: ${Math.round(rec.score)} / 100` : "Unavailable";

      const reason = document.createElement("p");
      reason.className = "text-muted";
      reason.textContent = rec.reason || "";

      const actions = document.createElement("div");
      actions.className = "actions";

      const planLink = document.createElement("a");
      planLink.href =
        `trip-planner.html?resort_id=${encodeURIComponent(rec.resort_id)}` +
        `&start_date=${encodeURIComponent(startDate)}&end_date=${encodeURIComponent(endDate)}&trip_type=PERSONAL`;
      planLink.className = "btn btn-primary";
      planLink.textContent = "Plan Trip";

      const detailsLink = document.createElement("a");
      detailsLink.href = `resort-details.html?resort_id=${encodeURIComponent(rec.resort_id)}`;
      detailsLink.className = "btn btn-secondary";
      detailsLink.textContent = "Details";

      actions.appendChild(detailsLink);
      actions.appendChild(planLink);

      card.appendChild(title);
      card.appendChild(badge);
      card.appendChild(reason);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  async function calculate() {
    showMessage("");
    const startDate = document.getElementById("rec-start").value;
    const endDate = document.getElementById("rec-end").value;
    const skiLevel = document.getElementById("rec-level").value;

    try {
      const data = await window.AlpineAlert.request("/recommendations", {
        method: "POST",
        body: {
          start_date: startDate,
          end_date: endDate,
          trip_type: "PERSONAL",
          ski_level: skiLevel,
        },
      });
      renderResults(data.items, startDate, endDate);
    } catch (err) {
      showMessage(err && err.message ? err.message : "Failed to calculate recommendations.");
    }
  }

  function init() {
    const today = new Date();
    const end = new Date(today);
    end.setDate(today.getDate() + 3);
    document.getElementById("rec-start").value = today.toISOString().slice(0, 10);
    document.getElementById("rec-end").value = end.toISOString().slice(0, 10);

    document.getElementById("rec-form").addEventListener("submit", (e) => {
      e.preventDefault();
      calculate();
    });
  }

  const ready = window.alpineReady || window.ucaReady;
  if (ready && typeof ready.then === "function") ready.then(init);
  else document.addEventListener("DOMContentLoaded", init);
})();