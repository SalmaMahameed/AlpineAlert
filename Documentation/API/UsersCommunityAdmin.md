# UCA HTTP API contract (shared baseline)

Base URL: stack output ApiBaseUrl. All routes require Authorization: Bearer <Cognito ID token>. API Gateway validates signature, issuer, audience and expiry. Lambda checks token_use, current application block status, ownership and current administrator group membership as appropriate.

| Method | Route | Body / response |
|---|---|---|
| GET | /users/me | User profile incl. user_id, role and status |
| GET | /reports?resort_id=<optional ID> | {items: Report[]} (active only) |
| POST | /reports | {resort_id, category, title, description, queue_minutes?, photo_key?} → 201 Report |
| POST | /reports/upload | {content_type} → {url, fields, key} (S3 POST) |
| GET | /reports/{report_id} | Report if active |
| PATCH | /reports/{report_id} | Complete editable report fields; author only |
| DELETE | /reports/{report_id} | Soft delete; author only |
| POST | /reports/{report_id}/vote | {vote: "up" or "down"} |
| POST | /reports/{report_id}/flag | {} |
| GET | /admin/stats | {users, blocked, published, flagged, expired, removed} |
| GET | /admin/reports | {items: Report[]} incl. flags and expired reports |
| PATCH | /admin/reports/{report_id} | {action: "remove" or "dismiss_flags"} |
| GET | /admin/users | {items: User[]} |
| PATCH | /admin/users/{user_id} | {status: "active" or "blocked"} |

Report responses expose photo_url rather than photo_key. Signed URLs expire after five minutes; refresh the list for new URLs. Categories: snow, crowd, slope, hazard, other. Invalid requests return 400; unauthorized 401; forbidden 403; not found 404; conflict/duplicate 409. Errors use {message: string}.

Registration, confirmation, resend, sign-in and password reset call Cognito directly using the public app client without a secret. No AWS access keys are used by browser code. ID tokens are kept in sessionStorage; sign-out clears the local token, not already-issued JWTs on other devices. Re-authenticate after expiry.

See Documentation/Integration/Shared-Contract.md and Documentation/API/AlpineAlert.openapi.json. The browser redirects a normal user to Community until the dashboard page and data service are integrated. GET /resorts and GET /resorts/{resort_id} return the shared catalog.

### Browser integration

Use the same script order and protected page elements as community.html. Keep page-specific work behind the account check. The dashboard's options-style helper delegates to the same client as `AlpineAlert.api(path, method, body)`. Pass a JSON object for the optional body. The client attaches the ID token and serializes the object once.

```js
window.alpineReady.then(async user => {
    if (!user) return;
    try {
        const {items} = await AlpineAlert.request("/reports", {method: "GET"});
        // Render the reports for the verified user.
        AlpineAlert.message(items.length + " reports loaded.", "success");
    } catch (error) {
        AlpineAlert.message(error.message);
    }
});
```

On a protected page, a 401 clears the session and returns to sign-in. A 403 for an action triggers a single GET /users/me recheck. A rejected account check (403) or an inactive account ends the session. An active account keeps the original action error and can continue. The client does not retry the failed action. A blocked user must sign in again after being unblocked if the client has cleared the session.
