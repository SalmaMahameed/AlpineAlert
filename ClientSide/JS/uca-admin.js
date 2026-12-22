ucaReady.then(user => {
    if (!user || user.role !== "admin") return;
    const {byId, api, node, action, message} = UCA;

    // F-1.18. Keep the six counters available if the review list cannot load.
    async function dashboard() {
        const stats = byId("stats");
        const flagged = byId("flagged-reports");
        const labels = {
            users: "Registered users", blocked: "Blocked users", published: "Published reports",
            flagged: "Flagged reports", expired: "Expired reports", removed: "Removed reports"
        };
        const data = await api("/admin/stats");
        stats.replaceChildren();
        for (const [key, label] of Object.entries(labels)) {
            const card = node("article", null, "card");
            card.append(node("p", label, "stat-label"), node("p", data[key], "stat-value"));
            stats.append(card);
        }
        if (!data.flagged) {
            flagged.textContent = "No reports are waiting for review.";
            return;
        }
        const result = await api("/admin/reports");
        const recent = result.items.filter(r => r.flags > 0).sort((a, b) => b.created_at - a.created_at).slice(0, 3);
        flagged.replaceChildren();
        if (!recent.length) flagged.textContent = "No reports are waiting for review.";
        for (const report of recent) {
            const item = node("p");
            item.append(node("strong", report.title), " · " + report.resort_name);
            flagged.append(item);
        }
    }

    // Get visible mobile labels from the same headings as the desktop table.
    function rowFor(body, values) {
        const headings = body.closest("table").querySelectorAll("th");
        const row = node("tr");
        values.forEach((value, index) => {
            const cell = node("td");
            cell.dataset.label = headings[index].textContent;
            cell.append(value);
            row.append(cell);
        });
        body.append(row);
    }

    function placeholder(body, text) {
        const row = node("tr");
        const cell = node("td", text);
        cell.colSpan = body.closest("table").querySelectorAll("th").length;
        row.append(cell);
        body.replaceChildren(row);
        return cell;
    }

    // F-1.19, F-1.23. A failed request is different from a successful, empty list.
    // Re-read the directory on retry, without repeating a moderation or access change.
    async function readDirectory(body, controls, endpoint, label, retry) {
        controls.forEach(control => control.disabled = true);
        placeholder(body, "Loading " + label.toLowerCase() + "…");
        try {
            const result = await api(endpoint);
            controls.forEach(control => control.disabled = false);
            return result.items;
        } catch (error) {
            message(error.message);
            const cell = placeholder(body, label + " are unavailable.");
            cell.append(" ", action("Try again", retry));
            return null;
        }
    }

    function statusLabel(status) {
        const label = node("span", status[0].toUpperCase() + status.slice(1), "uca-status");
        label.dataset.status = status;
        return label;
    }

    // F-1.23–F-1.25. Expired is a display state, never a new API status.
    const reportBody = byId("admin-reports");
    const statusFilter = byId("status-filter");
    const resortFilter = byId("resort-filter");
    let reports = [];
    function renderReports() {
        reportBody.replaceChildren();
        for (const r of reports) {
            const displayed = r.status === "published" && r.expired ? "expired" : r.status;
            const status = statusFilter.value;
            const matches = status === "all" || displayed === status || (status === "flagged" && r.flags > 0);
            if (!matches) continue;
            if (resortFilter.value && r.resort_id !== resortFilter.value) continue;
            const detail = node("div");
            const time = new Date(r.created_at * 1000).toLocaleString();
            detail.append(node("strong", r.title), node("p", r.author_name + " · " + r.category, "text-muted"),
                node("p", r.description, "uca-report-description"));
            if (Number.isInteger(r.queue_minutes)) {
                detail.append(node("p", "Reported queue: " + r.queue_minutes + " min"));
            }
            detail.append(node("p", time + " · " + r.up_votes + " helpful · " + r.down_votes + " not helpful", "text-muted"));
            if (r.photo_url) {
                const link = node("a", "View photo");
                link.href = r.photo_url;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                detail.append(link);
            }
            const controls = node("div", null, "uca-table-actions");
            async function moderate(operation) {
                await api("/admin/reports/" + encodeURIComponent(r.report_id), "PATCH", {action: operation});
                await loadReports();
            }
            if (r.status === "published") controls.append(action("Remove", async () => {
                if (confirm("Remove this report from the community?")) await moderate("remove");
            }, "btn--danger"));
            if (r.flags > 0) controls.append(action("Dismiss flags", () => moderate("dismiss_flags")));
            if (!controls.childElementCount) controls.textContent = "No actions";
            rowFor(reportBody, [detail, r.resort_name, statusLabel(displayed), r.flags, controls]);
        }
        if (!reportBody.children.length) placeholder(reportBody, "No matching reports.");
    }

    async function loadReports() {
        const items = await readDirectory(reportBody, [statusFilter, resortFilter],
            "/admin/reports", "Reports", loadReports);
        if (!items) return;
        reports = items;
        const selected = resortFilter.value;
        const resorts = new Map(reports.map(r => [r.resort_id, r.resort_name]));
        resortFilter.replaceChildren(new Option("All resorts", ""));
        for (const [id, name] of resorts) resortFilter.add(new Option(name, id));
        if (resorts.has(selected)) resortFilter.value = selected;
        renderReports();
    }

    // F-1.19–F-1.22. The only editable account field here is access status.
    const userBody = byId("admin-users");
    const search = byId("user-filter");
    let users = [];
    function renderUsers() {
        const term = search.value.trim().toLowerCase();
        userBody.replaceChildren();
        for (const account of users) {
            if (!(account.name + " " + account.email).toLowerCase().includes(term)) continue;
            let control = "Protected";
            if (account.role === "user" && account.user_id !== user.user_id) {
                const blocked = account.status === "blocked";
                const label = blocked ? "Unblock" : "Block";
                control = action(label, async () => {
                    if (!confirm(label + " " + account.email + "?")) return;
                    await api("/admin/users/" + encodeURIComponent(account.user_id), "PATCH",
                        {status: blocked ? "active" : "blocked"});
                    await loadUsers();
                }, blocked ? "btn--outline" : "btn--danger");
            }
            rowFor(userBody, [account.name, account.email, account.role, statusLabel(account.status), control]);
        }
        if (!userBody.children.length) placeholder(userBody, "No matching users.");
    }
    async function loadUsers() {
        const items = await readDirectory(userBody, [search], "/admin/users", "Accounts", loadUsers);
        if (!items) return;
        users = items;
        renderUsers();
    }

    if (byId("stats")) dashboard().catch(error => {
        if (!byId("stats").children.length) byId("stats").replaceChildren();
        byId("flagged-reports").textContent = "The review list is unavailable.";
        message(error.message);
    });
    if (reportBody) {
        if (new URLSearchParams(location.search).get("status") === "flagged") statusFilter.value = "flagged";
        statusFilter.addEventListener("change", renderReports);
        resortFilter.addEventListener("change", renderReports);
        loadReports();
    }
    if (userBody) {
        search.addEventListener("input", renderUsers);
        loadUsers();
    }
});
