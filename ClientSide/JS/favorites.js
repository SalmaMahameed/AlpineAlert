/**
 * AlpineAlert — Favorites Page Script
 * Owner: Roi Gisman
 * Feature IDs: F-2.13, F-2.14
 * APIs: GET /users/me/targets, PATCH /users/me/targets/{resort_id}
 */
(function () {
  "use strict";

  let watchedIds = [];

  function showMessage(text) {
    const box = document.getElementById("message");
    if (!box) return;
    box.textContent = text;
    box.hidden = !text;
  }

  function renderFavorites(items) {
    const container = document.getElementById("favorites-list");
    container.innerHTML = "";

    const active = (items || []).filter((t) => t.watch_enabled === true);
    watchedIds = active.map((t) => t.resort_id);

    const compareBtn = document.getElementById("compare-favorites-btn");
    compareBtn.disabled = watchedIds.length < 2;

    if (active.length === 0) {
      container.innerHTML = '<p class="text-muted">No favorite resorts saved yet.</p>';
      return;
    }

    active.forEach((target) => {
      const card = document.createElement("article");
      card.className = "card";

      const title = document.createElement("h3");
      title.textContent = target.resort_id;

      const actions = document.createElement("div");
      actions.className = "actions";

      const details = document.createElement("a");
      details.href = `resort-details.html?resort_id=${encodeURIComponent(target.resort_id)}`;
      details.className = "btn btn-secondary";
      details.textContent = "Details";

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "btn btn-secondary";
      removeBtn.textContent = "Remove";
      removeBtn.addEventListener("click", async () => {
        try {
          await window.AlpineAlert.request(
            `/users/me/targets/${encodeURIComponent(target.resort_id)}`,
            { method: "PATCH", body: { watch_enabled: false } }
          );
          await loadFavorites();
        } catch (err) {
          showMessage(err && err.message ? err.message : "Failed to remove favorite.");
        }
      });

      actions.appendChild(details);
      actions.appendChild(removeBtn);

      card.appendChild(title);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  async function loadFavorites() {
    showMessage("");
    try {
      const data = await window.AlpineAlert.request("/users/me/targets", { method: "GET" });
      renderFavorites(data.items);
    } catch (err) {
      showMessage(err && err.message ? err.message : "Failed to load favorites.");
    }
  }

  function init() {
    document.getElementById("compare-favorites-btn").addEventListener("click", () => {
      if (watchedIds.length >= 2) {
        window.location.href = `resort-comparison.html?resort_ids=${encodeURIComponent(watchedIds.join(","))}`;
      }
    });
    loadFavorites();
  }

  const ready = window.alpineReady || window.ucaReady;
  if (ready && typeof ready.then === "function") ready.then(init);
  else document.addEventListener("DOMContentLoaded", init);
})();