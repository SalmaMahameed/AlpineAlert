// F-1.6, F-1.7. The server verifies the account before any protected data is loaded.
window.alpineReady = new Promise(resolve => {
    document.addEventListener("DOMContentLoaded", async () => {
        const {byId, message, api, token, signOut, node} = UCA;
        const content = byId("protected-content");
        const logout = byId("logout");
        function clearView() {
            content.hidden = true;
            byId("admin-nav").hidden = true;
            byId("account-name").textContent = "";
            logout.hidden = true;
        }
        logout.addEventListener("click", () => {
            clearView();
            signOut();
            location.replace("home.html");
        });
        // Recheck the session when Back restores a cached page after sign-out.
        window.addEventListener("pagehide", clearView);
        window.addEventListener("pageshow", event => {
            if (event.persisted) location.reload();
        });

        const toggle = document.querySelector("[data-menu-toggle]");
        const sidebar = byId("app-sidebar");
        if (toggle && sidebar) {
            function closeMenu() {
                sidebar.classList.remove("is-open");
                toggle.setAttribute("aria-expanded", "false");
            }
            // layout.js opens the menu. Make its first link reachable from the keyboard.
            toggle.addEventListener("click", () => {
                if (sidebar.classList.contains("is-open")) sidebar.querySelector("a")?.focus();
            });
            matchMedia("(max-width: 720px)").addEventListener("change", closeMenu);
            document.addEventListener("keydown", event => {
                if (event.key === "Escape" && sidebar.classList.contains("is-open")) {
                    closeMenu();
                    toggle.focus();
                }
            });
        }
        try {
            if (!token()) throw new Error("Sign in to access this page.");
            logout.hidden = false;
            const user = await api("/users/me");
            if (user.status !== "active") {
                signOut();
                logout.hidden = true;
                throw new Error("This account is not active.");
            }
            byId("account-name").textContent = user.name || user.email || "Skier";
            if (document.querySelector("main").dataset.admin === "true" && user.role !== "admin") {
                throw new Error("Administrator access is required.");
            }
            byId("admin-nav").hidden = user.role !== "admin";
            content.hidden = false;
            resolve(user);
        } catch (error) {
            message(error.message);
            const link = node("a", "Go to login");
            link.href = "login.html";
            byId("message").append(" ", link);
            resolve(null);
        } finally {
            byId("auth-loading").hidden = true;
        }
    });
});

window.ucaReady = window.alpineReady;
