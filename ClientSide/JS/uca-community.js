ucaReady.then(user => {
    if (!user) return;
    const {byId, api, node, action, message} = UCA;
    const list = byId("reports");
    const filter = byId("resort-filter");
    const sort = byId("sort-reports");
    let reports = [];
    const resortName = report => report.resort_name || report.resort_id;

    // F-1.8, F-1.9, F-1.17. Keep the API order intact when changing the view.
    function render() {
        const term = filter.value.trim().toLowerCase();
        const visible = reports.filter(r =>
            (resortName(r) + " " + r.resort_id).toLowerCase().includes(term));
        visible.sort((a, b) => {
            if (sort.value === "oldest") return a.created_at - b.created_at;
            if (sort.value === "helpful" && a.up_votes !== b.up_votes) return b.up_votes - a.up_votes;
            return b.created_at - a.created_at;
        });
        list.replaceChildren();
        if (!visible.length) {
            const empty = node("div", null, "card");
            empty.append(node("p", term ? "No reports match this resort." : "No current reports yet."));
            if (term) empty.append(action("Clear filter", () => {
                filter.value = "";
                filter.focus();
                render();
            }));
            list.append(empty);
        }
        for (const report of visible) list.append(reportCard(report));
    }

    function reportCard(r) {
        const card = node("article", null, "card");
        const time = new Date(r.created_at * 1000).toLocaleString();
        card.append(node("h2", r.title),
            node("p", [resortName(r), r.category, r.author_name, time].join(" · "), "uca-report-meta"),
            node("p", r.description, "uca-report-description"));
        if (r.photo_url) {
            const img = node("img", null, "uca-report-photo");
            img.src = r.photo_url;
            img.alt = "Photo from " + resortName(r);
            img.loading = "lazy";
            card.append(img);
        }
        if (Number.isInteger(r.queue_minutes)) card.append(node("p", "Reported queue: " + r.queue_minutes + " min"));
        // F-1.13. Agreement reflects user votes only.
        const total = r.up_votes + r.down_votes;
        const score = total ? Math.round(r.up_votes / total * 100) + "% helpful · " + total + (total === 1 ? " vote" : " votes") : "No votes yet";
        card.append(node("p", score, "text-muted"));
        // F-1.8. Only link a resort once the integrated details page is available.
        if (r.resort_id && AlpineConfig.enabledPages?.includes("resort-details.html")) {
            const details = node("a", "View resort details");
            details.href = "resort-details.html?resort_id=" + encodeURIComponent(r.resort_id);
            details.setAttribute("aria-label", "View resort details for " + resortName(r));
            card.append(details);
        }
        const controls = node("div", null, "actions");
        const id = encodeURIComponent(r.report_id);
        const path = "/reports/" + id;
        if (r.author_id === user.user_id) {
            // F-1.15, F-1.16
            const edit = node("a", "Edit", "btn btn--outline");
            edit.href = "create-report.html?id=" + id;
            controls.append(edit, action("Delete", async () => {
                if (!confirm("Delete your report?")) return;
                await api(path, "DELETE");
                await load();
            }, "btn--danger"));
        } else {
            // F-1.12, F-1.14. The service enforces ownership and duplicate checks.
            async function vote(value) {
                await api(path + "/vote", "POST", {vote: value});
                await load();
            }
            controls.append(
                action("Helpful (" + r.up_votes + ")", () => vote("up")),
                action("Not helpful (" + r.down_votes + ")", () => vote("down")),
                action("Flag report", async () => {
                    if (!confirm("Flag this report for administrator review?")) return;
                    await api(path + "/flag", "POST", {});
                    message("Report flagged for review.", "success");
                })
            );
        }
        card.append(controls);
        return card;
    }

    let latestRequest = 0;
    async function load() {
        const request = ++latestRequest;
        byId("refresh").disabled = true;
        // F-1.8, F-1.9. Filter only after a successful response, including on retry.
        filter.disabled = sort.disabled = true;
        list.setAttribute("aria-busy", "true");
        try {
            const result = await api("/reports");
            if (request !== latestRequest) return;
            reports = result.items;
            filter.disabled = sort.disabled = false;
            const names = [...new Set(reports.map(resortName))].sort();
            byId("resort-options").replaceChildren(...names.map(name => new Option(name, name)));
            render();
        } catch (error) {
            if (request !== latestRequest) return;
            reports = [];
            list.replaceChildren();
            message(error.message + " Try refreshing the reports.");
        } finally {
            if (request === latestRequest) {
                byId("refresh").disabled = false;
                list.removeAttribute("aria-busy");
            }
        }
    }
    filter.addEventListener("input", render);
    sort.addEventListener("change", render);
    byId("refresh").addEventListener("click", () => {
        message("");
        load();
    });
    load();
});
