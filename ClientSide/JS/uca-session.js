// F-1.6, F-1.7. The server verifies the account before any protected data is loaded.
window.alpineReady = new Promise(resolve => {
    document.addEventListener("DOMContentLoaded", async () => {
        const {byId, message, api, token, signOut, node} = UCA;
        const content = byId("protected-content");
        const logout = byId("logout");
        const loading = byId("auth-loading");
        const adminNav = byId("admin-nav");
        const account = byId("account-name");
        const main = document.querySelector("main");
        const notice = byId("message");
        document.body.dataset.protected = "true";
        if (content) content.hidden = true;
        if (!content || !logout || !loading || !adminNav || !account || !main || !notice) {
            if (loading) loading.hidden = true;
            const error = node("p", "This page is missing required account controls.");
            error.setAttribute("role", "alert");
            document.body.prepend(error);
            resolve(null);
            return;
        }
        function clearView() {
            content.hidden = true;
            adminNav.hidden = true;
            account.textContent = "";
            logout.hidden = true;
        }
        clearView();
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
            const user = await api("/users/me");
            logout.hidden = false;
            account.textContent = user.name || user.email || "Skier";
            if (main.dataset.admin === "true" && user.role !== "admin") {
                throw new Error("Administrator access is required.");
            }
            adminNav.hidden = user.role !== "admin";
            const nav = document.querySelector('nav[aria-label="Workspace"]');
            if (nav) {
                // F-1.7. Insert only tested team pages. Keep existing module links and their current-page markers.
                const community = nav.querySelector(':scope > a[href="community.html"]');
                const home = nav.querySelector(':scope > a[href="home.html"]');
                const pages = [
                    ["dashboard.html", "Overview", community],
                    ["explore-resorts.html", "Explore resorts", community],
                    ["resort-comparison.html", "Compare resorts", community],
                    ["favorites.html", "Favorites", community],
                    ["recommendations.html", "Recommendations", community],
                    ["my-trips.html", "My trips", community],
                    ["notifications.html", "Notifications", home],
                    ["alert-settings.html", "Alert settings", home],
                    ["my-profile.html", "My profile", home]
                ];
                for (const [file, label, before] of pages) {
                    const available = file === "dashboard.html" ? AlpineConfig.userLandingPage === file :
                        AlpineConfig.enabledPages?.includes(file);
                    if (!available || nav.querySelector('a[href="' + file + '"]')) continue;
                    const link = node("a", label);
                    link.href = file;
                    if (link.pathname === location.pathname) link.setAttribute("aria-current", "page");
                    nav.insertBefore(link, before);
                }
            }
            content.hidden = false;
            resolve(user);
        } catch (error) {
            // A module may place its own message box inside the still-hidden page.
            let target = notice;
            if (content.contains(notice)) {
                target = node("p", error.message, "uca-message error");
                target.setAttribute("role", "alert");
                content.before(target);
            } else {
                message(error.message);
            }
            const link = node("a", "Go to login");
            link.href = "login.html";
            target.append(" ", link);
            resolve(null);
        } finally {
            loading.hidden = true;
        }
    });
});

window.ucaReady = window.alpineReady;
