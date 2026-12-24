/**
 * AlpineAlert — Explore Resorts Page Script
 * Owner: Roi Gisman
 * Feature IDs: F-2.5, F-2.6
 * API: GET /resorts
 */
(function () {
  "use strict";

  let allResorts = [];
  const selectedIds = new Set();

  function showMessage(text) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.hidden = !text;
  }

  function updateCompareButton() {
    const btn = document.getElementById("compare-btn");
    btn.textContent = `Compare Selected (${selectedIds.size})`;
    btn.disabled = selectedIds.size < 2;
  }

  function populateCountries(resorts) {
    const select = document.getElementById("country-filter");
    const countries = [...new Set(resorts.map((r) => r.country))].sort();
    countries.forEach((country) => {
      const opt = document.createElement("option");
      opt.value = country;
      opt.textContent = country;
      select.appendChild(opt);
    });
  }

  function renderResorts() {
    const query = document.getElementById("search-input").value.trim().toLowerCase();
    const country = document.getElementById("country-filter").value;
    const level = document.getElementById("level-filter").value;
    const container = document.getElementById("resorts-list");
    container.innerHTML = "";

    const filtered = allResorts.filter((r) => {
      const matchesQuery =
        !query ||
        r.name.toLowerCase().includes(query) ||
        r.region.toLowerCase().includes(query) ||
        r.country.toLowerCase().includes(query);
      const matchesCountry = !country || r.country === country;
      const matchesLevel =
        !level || (Array.isArray(r.supported_levels) && r.supported_levels.includes(level));
      return matchesQuery && matchesCountry && matchesLevel;
    });

    if (filtered.length === 0) {
      container.innerHTML = '<p class="text-muted">No resorts match your filters.</p>';
      return;
    }

    filtered.forEach((resort) => {
      const card = document.createElement("article");
      card.className = "card";

      const title = document.createElement("h3");
      title.textContent = resort.name;

      const meta = document.createElement("p");
      meta.className = "text-muted";
      meta.textContent = `${resort.region}, ${resort.country} • ${resort.time_zone}`;

      const levels = document.createElement("p");
      levels.textContent = `Levels: ${(resort.supported_levels || []).join(", ")}`;

      const checkLabel = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = selectedIds.has(resort.resort_id);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) selectedIds.add(resort.resort_id);
        else selectedIds.delete(resort.resort_id);
        updateCompareButton();
      });
      checkLabel.appendChild(checkbox);
      checkLabel.append(" Select for comparison");

      const actions = document.createElement("div");
      actions.className = "actions";
      const detailsLink = document.createElement("a");
      detailsLink.href = `resort-details.html?resort_id=${encodeURIComponent(resort.resort_id)}`;
      detailsLink.className = "btn btn-secondary";
      detailsLink.textContent = "Details";
      actions.appendChild(detailsLink);

      card.appendChild(title);
      card.appendChild(meta);
      card.appendChild(levels);
      card.appendChild(checkLabel);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  async function init() {
    document.getElementById("search-input").addEventListener("input", renderResorts);
    document.getElementById("country-filter").addEventListener("change", renderResorts);
    document.getElementById("level-filter").addEventListener("change", renderResorts);
    document.getElementById("compare-btn").addEventListener("click", () => {
      if (selectedIds.size >= 2) {
        const ids = Array.from(selectedIds).join(",");
        window.location.href = `resort-comparison.html?resort_ids=${encodeURIComponent(ids)}`;
      }
    });

    try {
      const data = await window.AlpineAlert.request("/resorts", { method: "GET" });
      allResorts = Array.isArray(data.items) ? data.items : [];
      populateCountries(allResorts);
      renderResorts();
    } catch (err) {
      showMessage(err && err.message ? err.message : "Failed to load resorts.");
    }
  }

  const ready = window.alpineReady || window.ucaReady;
  if (ready && typeof ready.then === "function") ready.then(init);
  else document.addEventListener("DOMContentLoaded", init);
})();