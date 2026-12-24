/**
 * AlpineAlert — Resort Details Page Script
 * Owner: Roi Gisman
 * Feature IDs: F-2.7, F-2.8, F-2.9, F-2.10
 * APIs: GET /resorts/{id}, GET /resorts/{id}/forecast, PATCH /users/me/targets/{id}, PATCH /users/me/presence
 */
(function () {
  "use strict";

  const params = new URLSearchParams(window.location.search);
  const resortId = params.get("resort_id");
  let isWatched = false;

  function showMessage(text) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.hidden = !text;
  }

  function formatVal(val, unit) {
    return typeof val === "number" ? `${val} ${unit}` : "Unavailable";
  }

  function renderForecast(items) {
    const wrap = document.getElementById("forecast-table-wrap");
    wrap.innerHTML = "";

    if (!Array.isArray(items) || items.length === 0) {
      wrap.innerHTML = '<p class="text-muted">No forecast or observation data available.</p>';
      return;
    }

    const table = document.createElement("table");
    table.className = "table";
    table.innerHTML = `
      <thead>
        <tr>
          <th>Time (UTC)</th>
          <th>Kind</th>
          <th>Temp (°C)</th>
          <th>Fresh Snow (cm)</th>
          <th>Wind (km/h)</th>
          <th>Visibility (m)</th>
        </tr>
      </thead>
      <tbody></tbody>
    `;
    const tbody = table.querySelector("tbody");

    items.forEach((slot) => {
      const tr = document.createElement("tr");
      const dt = new Date(slot.slot_utc * 1000).toISOString().replace("T", " ").slice(0, 16);
      tr.innerHTML = `
        <td>${dt}</td>
        <td>${slot.kind}</td>
        <td>${formatVal(slot.temp_c, "°C")}</td>
        <td>${formatVal(slot.fresh_snow_cm, "cm")}</td>
        <td>${formatVal(slot.wind_kmh, "km/h")}</td>
        <td>${formatVal(slot.visibility_m, "m")}</td>
      `;
      tbody.appendChild(tr);
    });

    wrap.appendChild(table);
  }

  function updateFavoriteButton() {
    const btn = document.getElementById("favorite-btn");
    btn.textContent = isWatched ? "Remove from Favorites" : "Save to Favorites";
  }

  async function init() {
    if (!resortId) {
      showMessage("Missing resort_id in URL.");
      return;
    }

    document.getElementById("plan-trip-link").href =
      `trip-planner.html?resort_id=${encodeURIComponent(resortId)}`;
    document.getElementById("community-link").href =
      `community.html?resort_id=${encodeURIComponent(resortId)}`;
    document.getElementById("create-report-link").href =
      `create-report.html?resort_id=${encodeURIComponent(resortId)}`;

    document.getElementById("favorite-btn").addEventListener("click", async () => {
      try {
        const res = await window.AlpineAlert.request(
          `/users/me/targets/${encodeURIComponent(resortId)}`,
          { method: "PATCH", body: { watch_enabled: !isWatched } }
        );
        isWatched = Boolean(res.watch_enabled);
        updateFavoriteButton();
      } catch (err) {
        showMessage(err && err.message ? err.message : "Failed to update favorite.");
      }
    });

    document.getElementById("checkin-btn").addEventListener("click", async () => {
      try {
        await window.AlpineAlert.request("/users/me/presence", {
          method: "PATCH",
          body: { resort_id: resortId },
        });
        showMessage(`Checked in to ${resortId} for 8 hours.`);
      } catch (err) {
        showMessage(err && err.message ? err.message : "Failed to check in.");
      }
    });

    try {
      const [resort, forecastData, targetsData] = await Promise.all([
        window.AlpineAlert.request(`/resorts/${encodeURIComponent(resortId)}`, { method: "GET" }),
        window.AlpineAlert.request(`/resorts/${encodeURIComponent(resortId)}/forecast`, { method: "GET" }),
        window.AlpineAlert.request("/users/me/targets", { method: "GET" }).catch(() => ({ items: [] })),
      ]);

      document.getElementById("resort-name").textContent = resort.name;
      document.getElementById("resort-meta").textContent =
        `${resort.region}, ${resort.country} • Levels: ${(resort.supported_levels || []).join(", ")}`;

      const target = (targetsData.items || []).find((t) => t.resort_id === resortId);
      isWatched = Boolean(target && target.watch_enabled);
      updateFavoriteButton();

      renderForecast(forecastData.items);
    } catch (err) {
      showMessage(err && err.message ? err.message : "Failed to load resort details.");
    }
  }

  const ready = window.alpineReady || window.ucaReady;
  if (ready && typeof ready.then === "function") ready.then(init);
  else document.addEventListener("DOMContentLoaded", init);
})();