ucaReady.then(async user => {
    if (!user) return;
    const {byId, api, message, bindForm} = UCA;
    const id = new URLSearchParams(location.search).get("id");
    const path = id ? "/reports/"+encodeURIComponent(id) : "/reports";
    // F-1.10, F-1.15, F-2.5 — load canonical identifiers, not typed resort names.
    const form = byId("report-form");
    try {
        const {items} = await api("/resorts");
        const select = byId("resort_id");
        for (const resort of items) {
            const option = document.createElement("option");
            option.value = resort.resort_id;
            option.textContent = resort.name;
            select.append(option);
        }
        if (!items.length) throw new Error("The resort catalog is empty. Ask the team to seed it.");
    } catch (error) { message(error.message); form.hidden = true; return; }
    const updateQueue = () => {
        const crowd = byId("category").value === "crowd";
        byId("queue-field").hidden = !crowd;
        byId("queue_minutes").disabled = !crowd;
    };
    byId("category").addEventListener("change", updateQueue);
    if (id) {
        try {
            const report = await api(path);
            if (report.author_id !== user.user_id) throw new Error("You may only edit your own report.");
            for (const key of ["resort_id","category","title","description"]) byId(key).value=report[key];
            byId("queue_minutes").value = report.queue_minutes ?? "";
            byId("existing-photo").hidden=!report.photo_url;
            document.querySelector("h1").textContent="Edit Report";
            byId("report-form").querySelector("button[type=submit]").textContent="Save Changes";
        } catch (error) { message(error.message); byId("report-form").hidden=true; return; }
    }
    // Prefill from Roi's Resort Details link, not an arbitrary new identifier.
    if (!id) {
        const selected = new URLSearchParams(location.search).get("resort_id");
        if (selected && [...byId("resort_id").options].some(o => o.value === selected))
            byId("resort_id").value = selected;
    }
    updateQueue();
    bindForm("report-form",async()=>{
        const body={};
        for(const key of ["resort_id","category","title","description"]) body[key]=byId(key).value.trim();
        if (body.category === "crowd" && byId("queue_minutes").value !== "")
            body.queue_minutes = Number(byId("queue_minutes").value);
        // F-1.11 — private image upload.
        const file=byId("photo").files[0];
        if(file){
            if(!["image/jpeg","image/png","image/webp"].includes(file.type)||!file.size||file.size>5*1024*1024) throw new Error("Select a JPEG, PNG or WebP image up to 5 MB.");
            const upload=await api("/reports/upload","POST",{content_type:file.type});
            const form=new FormData();
            for(const [key,value] of Object.entries(upload.fields)) form.append(key,value);
            form.append("file",file);
            const response=await fetch(upload.url,{method:"POST",body:form});
            if(!response.ok) throw new Error("Image upload failed.");
            body.photo_key=upload.key;
        }
        await api(path,id?"PATCH":"POST",body);
        location.href="community.html";
    });
});
