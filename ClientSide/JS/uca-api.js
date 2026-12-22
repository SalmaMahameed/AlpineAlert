// Module-specific helpers; no AWS secrets belong in browser code.
(() => {
    "use strict";
    const config = window.AlpineConfig;
    const key = "alpinealert.uca.idToken";
    const byId = id => document.getElementById(id);
    function message(text, type = "error") {
        const el = byId("message");
        if (!el) return;
        el.textContent = text;
        el.className = "uca-message " + type;
        el.hidden = !text;
        if (text && type === "error") el.focus();
    }
    function token() { return sessionStorage.getItem(key); }
    function saveToken(value) { sessionStorage.setItem(key, value); }
    function signOut() { sessionStorage.removeItem(key); }
    function assertConfig() {
        if (!config.clientId || !config.userPoolId || !config.apiBaseUrl)
            throw new Error("AWS is not configured yet. Set the public stack outputs in uca-config.js.");
    }
    async function cognito(action, body) {
        assertConfig();
        const response = await fetch("https://cognito-idp." + config.region + ".amazonaws.com/", {
            method: "POST",
            headers: {"Content-Type":"application/x-amz-json-1.1","X-Amz-Target":"AWSCognitoIdentityProviderService." + action},
            body: JSON.stringify({...body, ClientId:config.clientId})
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || data.__type || "Authentication failed.");
        return data;
    }
    async function api(path, method = "GET", body) {
        assertConfig();
        const idToken = token();
        if (!idToken) throw new Error("Please sign in.");
        const response = await fetch(config.apiBaseUrl.replace(/\/$/, "") + path, {
            method, headers: {"Authorization":"Bearer " + idToken, ...(body === undefined ? {} : {"Content-Type":"application/json"})},
            ...(body === undefined ? {} : {body: JSON.stringify(body)})
        });
        const data = await response.json().catch(() => ({}));
        // F-1.7. An expired session must not leave an interactive protected page.
        if (response.status === 401 && token() === idToken) {
            signOut();
            if (document.body.dataset.protected === "true") location.replace("login.html?expired=1");
        }
        if (!response.ok) {
            const error = new Error(data.message || "Request failed (" + response.status + ").");
            error.status = response.status;
            throw error;
        }
        return data;
    }
    function bindForm(id, handler) {
        const form = byId(id);
        if (!form) return;
        form.addEventListener("submit", async event => {
            event.preventDefault();
            if (form.getAttribute("aria-busy") === "true") return;
            form.setAttribute("aria-busy", "true");
            const buttons = [...form.querySelectorAll("button:enabled")];
            buttons.forEach(b => b.disabled = true);
            message("");
            try { await handler(); }
            catch (error) { message(error.message); }
            finally {
                form.removeAttribute("aria-busy");
                buttons.forEach(b => b.disabled = false);
            }
        });
    }
    function node(tag, text, className) {
        const el = document.createElement(tag);
        if (text !== undefined && text !== null) el.textContent = String(text);
        if (className) el.className = className;
        return el;
    }
    function action(label, handler, style = "btn--outline") {
        const b = node("button", label, "btn " + style);
        b.type = "button";
        b.addEventListener("click", async () => {
            b.disabled = true;
            message("");
            try { await handler(); } catch (error) { message(error.message); }
            finally { b.disabled = false; }
        });
        return b;
    }
    window.AlpineAlert = {byId, message, token, saveToken, signOut, cognito, api, bindForm, node, action};
    window.UCA = window.AlpineAlert; // same session for all modules
})();
