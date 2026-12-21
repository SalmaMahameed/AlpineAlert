ucaReady.then(user=>{
    if(!user)return;
    const {byId,api,node,action,message}=UCA;
    function cell(row,value){row.append(node("td",value));}
    // F-1.18
    async function dashboard(){
        const data=await api("/admin/stats");
        const stats=byId("stats");stats.replaceChildren();
        for(const [label,key] of [["Registered users","users"],["Blocked users","blocked"],["Published reports","published"],["Flagged reports","flagged"],["Expired reports","expired"],["Removed reports","removed"]]){
            const card=node("article",null,"card");card.append(node("p",label,"stat-label"),node("p",data[key],"stat-value"));stats.append(card);
        }
    }
    let reports=[],users=[];
    // F-1.23, F-1.24, F-1.25
    function renderReports(){
        const body=byId("admin-reports"); body.replaceChildren();
        const filter=byId("status-filter").value;
        for(const r of reports.filter(r=>filter==="all"||(filter==="flagged"?r.flags>0:r.status===filter))){
            const row=node("tr"); const report=node("td");report.append(node("strong",r.title),node("p",r.description,"uca-report-description"));
            if(r.photo_url){const a=node("a","View photo");a.href=r.photo_url;a.target="_blank";a.rel="noopener noreferrer";report.append(a);}
            row.append(report);cell(row,r.resort_name || r.resort_id || r.resort);cell(row,r.status+(r.expired?" (expired)":""));cell(row,r.flags);
            const td=node("td",null,"uca-table-actions");
            const path="/admin/reports/"+encodeURIComponent(r.report_id);
            if(r.status==="published")td.append(action("Remove",async()=>{if(confirm("Remove this report?")){await api(path,"PATCH",{action:"remove"});await loadReports();}},"btn--danger"));
            if(r.flags>0)td.append(action("Dismiss flags",async()=>{await api(path,"PATCH",{action:"dismiss_flags"});await loadReports();}));
            row.append(td);body.append(row);
        }
        if(!body.children.length){const row=node("tr");const td=node("td","No matching reports.");td.colSpan=5;row.append(td);body.append(row);}
    }
    async function loadReports(){reports=(await api("/admin/reports")).items;renderReports();}
    // F-1.19–F-1.22
    function renderUsers(){
        const body=byId("admin-users");body.replaceChildren();
        const filter=byId("user-filter").value.trim().toLowerCase();
        for(const u of users.filter(u=>(u.name+" "+u.email).toLowerCase().includes(filter))){
            const row=node("tr");cell(row,u.name);cell(row,u.email);cell(row,u.role);cell(row,u.status);
            const td=node("td");
            if(u.role!=="admin"&&u.user_id!==user.user_id){
                const blocked=u.status==="blocked";
                td.append(action(blocked?"Unblock":"Block",async()=>{if(confirm((blocked?"Unblock ":"Block ")+u.email+"?")){await api("/admin/users/"+encodeURIComponent(u.user_id),"PATCH",{status:blocked?"active":"blocked"});await loadUsers();}},blocked?"btn--outline":"btn--danger"));
            }else td.textContent="Protected";
            row.append(td);body.append(row);
        }
        if(!body.children.length){const row=node("tr");const td=node("td","No matching users.");td.colSpan=5;row.append(td);body.append(row);}
    }
    async function loadUsers(){users=(await api("/admin/users")).items;renderUsers();}
    if(byId("stats"))dashboard().catch(e=>message(e.message));
    if(byId("admin-reports")){byId("status-filter").addEventListener("change",renderReports);loadReports().catch(e=>message(e.message));}
    if(byId("admin-users")){byId("user-filter").addEventListener("input",renderUsers);loadUsers().catch(e=>message(e.message));}
});
