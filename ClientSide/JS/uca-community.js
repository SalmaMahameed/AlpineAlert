ucaReady.then(user => {
    if (!user) return;
    const {byId, api, node, action, message} = UCA;
    let reports = [];
    // F-1.8, F-1.9, F-1.12, F-1.14, F-1.15, F-1.16
    function render() {
        const filter = byId("resort-filter").value.trim().toLowerCase();
        const list = byId("reports"); list.replaceChildren();
        const filtered = reports.filter(r => ((r.resort_name || r.resort_id || r.resort || "") + " " + (r.resort_id || "")).toLowerCase().includes(filter));
        if (!filtered.length) list.append(node("p","No current reports found.","card"));
        for (const r of filtered) {
            const card = node("article", null, "card");
            card.append(node("h2",r.title), node("p",(r.resort_name || r.resort_id || r.resort)+" · "+r.category+" · "+r.author_name+" · "+new Date(r.created_at*1000).toLocaleString(),"uca-report-meta"),node("p",r.description,"uca-report-description"));
            if (r.photo_url) {
                const img = node("img",null,"uca-report-photo"); img.src=r.photo_url; img.alt="User-submitted resort observation"; img.loading="lazy"; card.append(img);
            }
            if (Number.isInteger(r.queue_minutes)) card.append(node("p","Reported queue: "+r.queue_minutes+" min","text-muted"));
            // F-1.13 — community agreement, not a safety certification.
            const total = r.up_votes+r.down_votes;
            card.append(node("p",total ? "Community agreement: "+Math.round(r.up_votes/total*100)+"% ("+total+" votes)" : "Not yet rated. Always check official resort guidance.","text-muted"));
            const controls = node("div",null,"actions");
            const path = "/reports/"+encodeURIComponent(r.report_id);
            if (r.author_id !== user.user_id) {
                controls.append(action("Helpful ("+r.up_votes+")",async()=>{await api(path+"/vote","POST",{vote:"up"});await load();}),
                    action("Not helpful ("+r.down_votes+")",async()=>{await api(path+"/vote","POST",{vote:"down"});await load();}),
                    action("Flag report",async()=>{if(confirm("Flag this report for administrator review?")){await api(path+"/flag","POST",{});message("Report flagged.","success");await load();}}));
            } else {
                const edit = node("a","Edit","btn btn--outline"); edit.href="create-report.html?id="+encodeURIComponent(r.report_id);
                controls.append(edit,action("Delete",async()=>{if(confirm("Delete your report?")){await api(path,"DELETE");await load();}},"btn--danger"));
            }
            card.append(controls); list.append(card);
        }
    }
    async function load(){ reports=(await api("/reports")).items; render(); }
    byId("resort-filter").addEventListener("input",render);
    byId("refresh").addEventListener("click",()=>load().catch(e=>message(e.message)));
    load().catch(e=>message(e.message));
});
