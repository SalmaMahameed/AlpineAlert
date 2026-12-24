document.addEventListener("DOMContentLoaded", () => {
    const {byId, message, cognito, api, saveToken, signOut, bindForm} = UCA;
    const value = id => byId(id).value.trim();
    const heading = document.querySelector("h1");
    const intro = byId("auth-intro");
    const originalHeading = heading.textContent;
    const originalIntro = intro.textContent;

    // F-1.1, F-1.4. Carry only known Home actions across registration and login.
    // The query string never supplies a URL or a role.
    const query = new URLSearchParams(location.search);
    const next = query.get("next");
    const destination = next === "explore" ? "explore-resorts.html" :
        next === "trip" ? "trip-planner.html" : null;
    const dashboard = AlpineConfig.userLandingPage === "dashboard.html";
    let landing = dashboard ? "dashboard.html" : "community.html";
    if (destination) {
        const note = byId("destination-note");
        const title = next === "explore" ? "“Explore resorts”" : "“Plan a trip”";
        if (AlpineConfig.enabledPages?.includes(destination)) {
            landing = destination;
            note.textContent = title + " will open after you log in as a skier.";
        } else {
            const fallback = dashboard ? "your dashboard" : "Community";
            note.textContent = title + " is not available yet. Skiers go to " + fallback + " after login.";
        }
        note.hidden = false;
        for (const link of document.querySelectorAll('a[href="login.html"], a[href="register.html"]')) {
            link.href = link.getAttribute("href") + "?next=" + next;
        }
    }

    function step(title = originalHeading, description = originalIntro) {
        message("");
        heading.textContent = title;
        intro.textContent = description;
    }
    // Match the user pool rules for new passwords. Never trim or log a password.
    function newPassword(id) {
        const password = byId(id).value;
        if (password.length < 8 || !/[a-z]/.test(password) || !/[A-Z]/.test(password) ||
            !/[0-9]/.test(password) || !/[^a-zA-Z0-9\s]/.test(password)) {
            throw new Error(byId("password-help").textContent);
        }
        return password;
    }
    function code(id) {
        if (!value(id)) throw new Error("Enter the code from your email.");
        return value(id);
    }
    function verifyStep() {
        step("Verify your email", "Enter the code sent to your email address.");
        byId("verify-email").value = value("email");
        byId("verify-code").value = "";
        byId("sign-up").hidden = true;
        byId("verify-section").hidden = false;
        byId(value("email") ? "verify-code" : "verify-email").focus();
    }

    // F-1.2, F-1.3. Existing users can resume verification without registering again.
    bindForm("register-form", async () => {
        if (!value("name")) throw new Error("Enter your full name.");
        if (byId("password").value !== byId("confirm-password").value) throw new Error("Passwords do not match.");
        await cognito("SignUp", {
            Username: value("email"), Password: newPassword("password"),
            UserAttributes: [{Name: "email", Value: value("email")}, {Name: "name", Value: value("name")}]
        });
        byId("password").value = byId("confirm-password").value = "";
        verifyStep();
    });
    byId("show-confirm")?.addEventListener("click", verifyStep);
    byId("back-register")?.addEventListener("click", () => {
        step();
        byId("verify-section").hidden = true;
        byId("sign-up").hidden = false;
        byId("email").focus();
    });
    bindForm("verify-form", async () => {
        await cognito("ConfirmSignUp", {Username: value("verify-email"), ConfirmationCode: code("verify-code")});
        step("Email verified", "Your AlpineAlert account is ready.");
        byId("verify-form").reset();
        byId("verify-section").hidden = true;
        const link = byId("login-link").querySelector("a");
        link.className = "btn";
        byId("login-link").replaceChildren(link);
        link.focus();
    });
    byId("resend-code")?.addEventListener("click", async event => {
        if (!byId("verify-email").reportValidity()) return;
        const button = event.currentTarget;
        button.disabled = true;
        try {
            await cognito("ResendConfirmationCode", {Username: value("verify-email")});
            byId("verify-code").value = "";
            byId("verify-code").focus();
            message("A new code has been sent.", "success");
        } catch (error) { message(error.message); }
        finally { button.disabled = false; }
    });

    // F-1.4, F-1.7. Only keep the token if the account check succeeds.
    if (byId("login-form")) {
        if (query.has("expired")) message("Your session expired. Sign in again.");
        else if (query.has("inactive")) message("Account access was denied. Contact the administrator.");
    }
    bindForm("login-form", async () => {
        signOut();
        const result = await cognito("InitiateAuth", {
            AuthFlow: "USER_PASSWORD_AUTH",
            AuthParameters: {USERNAME: value("email"), PASSWORD: byId("password").value}
        });
        if (!result.AuthenticationResult?.IdToken) throw new Error("Additional authentication is required. Contact the administrator.");
        saveToken(result.AuthenticationResult.IdToken);
        try {
            const me = await api("/users/me");
            location.replace(me.role === "admin" ? "admin-dashboard.html" : landing);
        } catch (error) {
            signOut();
            throw error;
        }
    });

    // F-1.5. Confirm the code against the exact email used in the last request.
    let resetEmail = "";
    function requestStep() {
        step("Reset password", "Enter your email to request a reset code.");
        byId("sign-in").hidden = true;
        byId("reset-section").hidden = false;
        byId("confirm-reset").reset();
        byId("confirm-reset").hidden = true;
        byId("request-reset").hidden = false;
        byId("reset-email").focus();
    }
    function signInStep() {
        step();
        byId("confirm-reset").reset();
        byId("reset-section").hidden = true;
        byId("sign-in").hidden = false;
        byId("password").value = "";
        byId("password").focus();
    }
    byId("show-reset")?.addEventListener("click", () => {
        byId("reset-email").value = value("email");
        requestStep();
    });
    byId("retry-reset")?.addEventListener("click", requestStep);
    byId("cancel-reset")?.addEventListener("click", signInStep);
    bindForm("request-reset", async () => {
        resetEmail = value("reset-email");
        await cognito("ForgotPassword", {Username: resetEmail});
        step("Choose a new password", "If the account exists, check your email for a reset code.");
        byId("request-reset").hidden = true;
        byId("confirm-reset").hidden = false;
        byId("reset-code").focus();
    });
    bindForm("confirm-reset", async () => {
        await cognito("ConfirmForgotPassword", {
            Username: resetEmail, ConfirmationCode: code("reset-code"), Password: newPassword("new-password")
        });
        byId("email").value = resetEmail;
        signInStep();
        message("Password reset. Sign in with your new password.", "success");
    });
});
