// Pages wait for a server-verified session before rendering protected content.
window.alpineReady = new Promise(resolve => {
    document.addEventListener("DOMContentLoaded", async () => {
        const {byId, message, api, token, signOut} = UCA;
        // F-1.6, F-1.7 — same verified session for all protected pages.
        byId("logout").addEventListener("click", () => { signOut(); location.href = "home.html"; });
        if (!token()) {
            byId("auth-loading").hidden = true;
            message("Sign in to access this page. AWS must be configured before authentication works.");
            const link = document.createElement("a"); link.href = "login.html"; link.textContent = "Go to Login";
            byId("message").append(" ", link); resolve(null); return;
        }
        try {
            const user = await api("/users/me");
            if (document.querySelector("main").dataset.admin === "true" && user.role !== "admin")
                throw new Error("Administrator access is required.");
            byId("account-name").textContent = user.name || user.email || "Skier";
            byId("admin-nav").hidden = user.role !== "admin";
            byId("protected-content").hidden = false;
            resolve(user);
        } catch (error) { message(error.message); resolve(null); }
        finally { byId("auth-loading").hidden = true; }
    });
});

window.ucaReady = window.alpineReady;
