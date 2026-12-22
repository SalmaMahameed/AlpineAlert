ucaReady.then(async user => {
    if (!user) return;
    const {byId, api, message, bindForm} = UCA;
    const query = new URLSearchParams(location.search);
    const id = query.get("id");
    const path = id ? "/reports/" + encodeURIComponent(id) : "/reports";
    const form = byId("report-form");
    const resortSelect = byId("resort_id");

    function updateQueue() {
        const show = byId("category").value === "crowd";
        byId("queue-field").hidden = !show;
        byId("queue_minutes").disabled = !show;
    }

    // F-1.10, F-1.15, F-2.5. Wait for both the catalog and the editable report.
    try {
        const {items} = await api("/resorts");
        if (!items.length) throw new Error("No resorts are available yet. Please try again later.");
        for (const resort of items) {
            resortSelect.add(new Option(resort.name, resort.resort_id));
        }
        if (id) {
            const report = await api(path);
            if (report.author_id !== user.user_id) throw new Error("You may only edit your own report.");
            for (const key of ["resort_id", "category", "title", "description"]) byId(key).value = report[key];
            if (!resortSelect.value) throw new Error("This resort is no longer in the catalog.");
            byId("queue_minutes").value = report.queue_minutes ?? "";
            byId("existing-photo").hidden = !report.photo_url;
            document.querySelector("h1").textContent = byId("page-title").textContent = "Edit Report";
            document.title = "AlpineAlert | Edit Report";
            byId("page-intro").textContent = "Changes keep the original publication and expiry times.";
            form.querySelector("button[type=submit]").textContent = "Save changes";
        } else {
            const selected = query.get("resort_id");
            if (items.some(r => r.resort_id === selected)) resortSelect.value = selected;
        }
    } catch (error) {
        message(error.message);
        byId("back-community").hidden = false;
        return;
    } finally {
        byId("report-loading").hidden = true;
    }

    // F-1.11. Attach the returned private key only after the upload succeeds.
    async function uploadPhoto(file) {
        if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
            !file.size || file.size > 5 * 1024 * 1024) {
            throw new Error("Select a JPEG, PNG or WebP image up to 5 MB.");
        }
        const upload = await api("/reports/upload", "POST", {content_type: file.type});
        const data = new FormData();
        for (const [key, value] of Object.entries(upload.fields)) data.append(key, value);
        data.append("file", file);
        const response = await fetch(upload.url, {method: "POST", body: data});
        if (!response.ok) throw new Error("Image upload failed. Your report was not published.");
        return upload.key;
    }

    byId("category").addEventListener("change", updateQueue);
    updateQueue();
    bindForm("report-form", async () => {
        const body = {};
        for (const field of ["resort_id", "category", "title", "description"]) {
            body[field] = byId(field).value.trim();
        }
        if (!body.title || !body.description) throw new Error("Enter a title and an observation.");
        const queue = byId("queue_minutes");
        if (body.category === "crowd" && queue.value !== "") body.queue_minutes = queue.valueAsNumber;
        const file = byId("photo").files[0];
        if (file) body.photo_key = await uploadPhoto(file);
        await api(path, id ? "PATCH" : "POST", body);
        location.replace("community.html");
    });
    form.hidden = false;
});
