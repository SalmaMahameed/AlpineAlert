ucaReady.then(async user => {
    if (!user) return;
    const {byId, api, message, bindForm} = UCA;
    const id = new URLSearchParams(location.search).get("id");
    const path = id ? "/reports/"+encodeURIComponent(id) : "/reports";
    if (id) {
        try {
            const report = await api(path);
            if (report.author_id !== user.user_id) throw new Error("You may only edit your own report.");
            for (const key of ["resort","category","title","description"]) byId(key).value=report[key];
            byId("existing-photo").hidden=!report.photo_url;
            document.querySelector("h1").textContent="Edit Report";
            byId("report-form").querySelector("button[type=submit]").textContent="Save Changes";
        } catch (error) { message(error.message); byId("report-form").hidden=true; return; }
    }
    bindForm("report-form",async()=>{
        const body={};
        for(const key of ["resort","category","title","description"]) body[key]=byId(key).value.trim();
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
