/**
 * AlpineAlert — Dashboard Page Script
 * Owner: Roi Gisman
 * Feature IDs: F-2.1, F-2.2, F-2.3, F-2.4
 * API: GET /dashboard (Cognito ID token via uca-api.js)
 */

(function () {
  "use strict";

  function showMessage(text) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.hidden = !text;
  }

  function renderKpis(data) {
    document.getElementById("kpi-favorites").textContent =
      typeof data.favorite_count === "number" ? data.favorite_count : "—";
    document.getElementById("kpi-trips").textContent =
      typeof data.upcoming_trip_count === "number" ? data.upcoming_trip_count : "—";
    document.getElementById("kpi-notifications").textContent =
      typeof data.unread_notification_count === "number"
        ? data.unread_notification_count
        : "—";
  }

  function renderWarning(warning) {
    const box = document.getElementById("weather-warning-box");
    const textEl = document.getElementById("weather-warning-text");
    if (!warning) {
      box.hidden = true;
      textEl.textContent = "";
      return;
    }
    textEl.textContent = warning;
    box.hidden = false;
  }

  function renderForecastDays(days) {
    const container = document.getElementById("forecast-chart");
    container.innerHTML = "";

    if (!Array.isArray(days) || days.length === 0) {
      container.innerHTML = '<p class="text-muted">No forecast data available.</p>';
      return;
    }

    days.forEach((day) => {
      const card = document.createElement("div");
      card.className = "card";

      const isAvailable = typeof day.fresh_snow_cm === "number";

      const dateEl = document.createElement("strong");
      dateEl.textContent = day.date;

      const valueEl = document.createElement("p");
      valueEl.className = isAvailable ? "card-value" : "text-muted";
      valueEl.textContent = isAvailable ? `${day.fresh_snow_cm} cm` : "Unavailable";

      card.appendChild(dateEl);
      card.appendChild(valueEl);
      container.appendChild(card);
    });
  }

  function renderRecommendations(items) {
    const container = document.getElementById("recommendations-list");
    container.innerHTML = "";

    if (!Array.isArray(items) || items.length === 0) {
      container.innerHTML = '<p class="text-muted">No recommendations available yet.</p>';
      return;
    }

    items.forEach((rec) => {
      const card = document.createElement("article");
      card.className = "card";

      const title = document.createElement("h3");
      title.textContent = rec.resort_id;

      const score = document.createElement("p");
      const hasScore = rec.available && typeof rec.score === "number";
      score.textContent = hasScore ? `Score: ${Math.round(rec.score)} / 100` : "Unavailable";
      score.className = hasScore ? "badge" : "text-muted";

      const reason = document.createElement("p");
      reason.className = "text-muted";
      reason.textContent = rec.reason || "No explanation available.";

      const actions = document.createElement("div");
      actions.className = "actions";

      const detailsLink = document.createElement("a");
      detailsLink.href = `resort-details.html?resort_id=${encodeURIComponent(rec.resort_id)}`;
      detailsLink.className = "btn btn-secondary";
      detailsLink.textContent = "Details";

      const planLink = document.createElement("a");
      planLink.href = `trip-planner.html?resort_id=${encodeURIComponent(rec.resort_id)}`;
      planLink.className = "btn btn-primary";
      planLink.textContent = "Plan Trip";

      actions.appendChild(detailsLink);
      actions.appendChild(planLink);

      card.appendChild(title);
      card.appendChild(score);
      card.appendChild(reason);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  async function loadDashboard() {
    showMessage("");
    try {
      const api = window.AlpineAlert;
      const data = await api.request("/dashboard", { method: "GET" });
      renderKpis(data);
      renderWarning(data.weather_warning);
      renderForecastDays(data.forecast_days);
      renderRecommendations(data.recommendations);
    } catch (err) {
      showMessage(err && err.message ? err.message : "Failed to load dashboard.");
    }
  }

  const ready = window.alpineReady || window.ucaReady;
  if (ready && typeof ready.then === "function") {
    ready.then(() => loadDashboard());
  } else {
    document.addEventListener("DOMContentLoaded", () => loadDashboard());
  }
})();