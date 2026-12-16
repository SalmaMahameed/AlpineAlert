document.addEventListener("DOMContentLoaded", () => {
    const {byId, message, cognito, api, saveToken, signOut, bindForm} = UCA;
    const value = id => byId(id).value.trim();
    const show = id => byId(id).hidden = false;
    bindForm("register-form", async () => {
        const password = byId("password").value;
        if (password !== byId("confirm-password").value) throw new Error("Passwords do not match.");
        await cognito("SignUp", {Username:value("email"), Password:password,
            UserAttributes:[{Name:"email",Value:value("email")},{Name:"name",Value:value("name")}]});
        byId("verify-email").value = value("email");
        show("verify-section");
        byId("register-form").hidden = true;
        message("Account created. Enter the verification code sent to your email.", "success");
    });
    byId("show-confirm")?.addEventListener("click", () => show("verify-section"));
    bindForm("verify-form", async () => {
        await cognito("ConfirmSignUp", {Username:value("verify-email"), ConfirmationCode:value("verify-code")});
        message("Email verified. You can now sign in.", "success");
        byId("verify-section").hidden = true;
    });
    byId("resend-code")?.addEventListener("click", async () => {
        try {
            if (!byId("verify-email").reportValidity()) return;
            await cognito("ResendConfirmationCode", {Username:value("verify-email")});
            message("Verification code sent.", "success");
        } catch (error) { message(error.message); }
    });
    bindForm("login-form", async () => {
        const result = await cognito("InitiateAuth", {AuthFlow:"USER_PASSWORD_AUTH",
            AuthParameters:{USERNAME:value("email"), PASSWORD:byId("password").value}});
        if (!result.AuthenticationResult?.IdToken) throw new Error("Additional authentication is required. Contact the administrator.");
        saveToken(result.AuthenticationResult.IdToken);
        try {
            const me = await api("/users/me");
            // Shared dashboard route is not final yet. Community is this module's landing page.
            location.href = me.role === "admin" ? "admin-dashboard.html" : "community.html";
        } catch (error) { signOut(); throw error; }
    });
    byId("show-reset")?.addEventListener("click", () => {
        show("reset-section"); byId("reset-email").value = byId("email").value;
    });
    let resetEmail = "";
    bindForm("request-reset", async () => {
        resetEmail = value("reset-email");
        await cognito("ForgotPassword", {Username:resetEmail});
        show("confirm-reset"); message("If the account exists, check your email for a reset code.", "success");
    });
    bindForm("confirm-reset", async () => {
        await cognito("ConfirmForgotPassword", {Username:resetEmail, ConfirmationCode:value("reset-code"), Password:byId("new-password").value});
        byId("reset-section").hidden = true; message("Password reset. You can now sign in.", "success");
    });
});
