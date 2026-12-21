# AlpineAlert — Functional specification: Users, Community & Admin

Owner: Salma Mahameed. Team IDs F-1.1–F-1.25 (previously UC-01–UC-25). See the shared feature registry for all modules.

## Roles

Visitor: public home, registration, email verification, login and password recovery. User: authenticated unblocked account, community read/create/vote/flag and own active report edit/delete. Admin: user permissions plus statistics, moderation and blocking/unblocking; no self/admin blocking. System: expiry at read time. Author is an ownership relationship, not a separate Cognito role.

## Screen and responsibility matrix

| ID | Screen | Actor | Function | Owner |
|---|---|---|---|---|
| F-1.1 | Home | Visitor | View Home | Salma Mahameed |
| F-1.2 | Register | Visitor | Register | Salma Mahameed |
| F-1.3 | Register | Visitor | Verify email | Salma Mahameed |
| F-1.4 | Login | User/Admin | Sign in | Salma Mahameed |
| F-1.5 | Login | Visitor/User | Reset password | Salma Mahameed |
| F-1.6 | Authenticated pages | User/Admin | Sign out | Salma Mahameed |
| F-1.7 | Login / protected pages | User/Admin | Check role | Salma Mahameed |
| F-1.8 | Community | User | View reports | Salma Mahameed |
| F-1.9 | Community | User | Filter reports | Salma Mahameed |
| F-1.10 | Create Report | User | Create report | Salma Mahameed |
| F-1.11 | Create Report | User | Upload photo | Salma Mahameed |
| F-1.12 | Community | User | Vote on report | Salma Mahameed |
| F-1.13 | Community | User | View community agreement | Salma Mahameed |
| F-1.14 | Community | User | Flag report | Salma Mahameed |
| F-1.15 | Community / Create Report | Author | Edit report | Salma Mahameed |
| F-1.16 | Community | Author | Delete report | Salma Mahameed |
| F-1.17 | Community / Manage Reports | System | Expire reports | Salma Mahameed |
| F-1.18 | Admin Dashboard | Admin | View statistics | Salma Mahameed |
| F-1.19 | Manage Users | Admin | View users | Salma Mahameed |
| F-1.20 | Manage Users | Admin | Search users | Salma Mahameed |
| F-1.21 | Manage Users | Admin | Block user | Salma Mahameed |
| F-1.22 | Manage Users | Admin | Unblock user | Salma Mahameed |
| F-1.23 | Manage Reports | Admin | View reports | Salma Mahameed |
| F-1.24 | Manage Reports | Admin | Remove report | Salma Mahameed |
| F-1.25 | Manage Reports | Admin | Dismiss flags | Salma Mahameed |

## Detailed scenarios

### F-1.1 — View Home
- Screen: Home
- Actor: Visitor
- Precondition: None
- Main flow: Open Home; read features and how-it-works; choose Login or Register.
- Alternative/error flow: Invalid navigation: return Home; authentication links open their respective pages.
- Postcondition: Public content displayed; no data changed.

### F-1.2 — Register
- Screen: Register
- Actor: Visitor
- Precondition: Email not registered; valid name/password.
- Main flow: Enter name, email and matching passwords; submit; Cognito creates unconfirmed account; show verification form.
- Alternative/error flow: Invalid/duplicate input or service failure: display error, remain on form.
- Postcondition: Unconfirmed account exists; verification required.

### F-1.3 — Verify email
- Screen: Register
- Actor: Visitor
- Precondition: Unconfirmed account and email code.
- Main flow: Enter email/code; Cognito confirms account; display success; link to Login.
- Alternative/error flow: Invalid/expired code: error; request resend.
- Postcondition: Account confirmed; login available.

### F-1.4 — Sign in
- Screen: Login
- Actor: User/Admin
- Precondition: Confirmed account, valid credentials.
- Main flow: Enter email/password; Cognito returns ID token; call /users/me; save session and navigate according to role.
- Alternative/error flow: Wrong credentials, blocked account or additional challenge: reject; clear failed session.
- Postcondition: Authenticated session; Community or Admin Dashboard.

### F-1.5 — Reset password
- Screen: Login
- Actor: Visitor/User
- Precondition: Existing account with verified email.
- Main flow: Request reset code; enter code and new password; Cognito confirms reset.
- Alternative/error flow: Invalid code/password: error; retry code request if needed.
- Postcondition: Password changed; user can sign in.

### F-1.6 — Sign out
- Screen: Authenticated pages
- Actor: User/Admin
- Precondition: Authenticated session.
- Main flow: Click Sign out; remove local ID token; navigate Home.
- Alternative/error flow: If session already missing, return Home.
- Postcondition: Browser session cleared; other issued tokens not revoked.

### F-1.7 — Check role
- Screen: Login / protected pages
- Actor: User/Admin
- Precondition: Valid Cognito ID token.
- Main flow: API Gateway validates JWT; Lambda checks sub, token type, block status and role; admin endpoints recheck group membership.
- Alternative/error flow: Missing/invalid token: 401; blocked or insufficient role: 403.
- Postcondition: Authorized operation only; admin navigation restricted.

### F-1.8 — View reports
- Screen: Community
- Actor: User
- Precondition: Authenticated unblocked user.
- Main flow: Request GET /reports; filter published and unexpired records; display newest first and signed photo URLs.
- Alternative/error flow: No results: show empty state; API error: show message.
- Postcondition: Current community reports shown.

### F-1.9 — Filter reports
- Screen: Community
- Actor: User
- Precondition: Report list loaded.
- Main flow: Enter resort text; filter loaded items by case-insensitive substring.
- Alternative/error flow: No match: empty state; clear filter to restore list.
- Postcondition: Filtered view; database unchanged.

### F-1.10 — Create report
- Screen: Create Report
- Actor: User
- Precondition: Authenticated unblocked user.
- Main flow: Select a catalog resort, category, title and description; optionally upload photo; submit; validate and save new UUID record.
- Alternative/error flow: Invalid fields/upload: display error; no report published.
- Postcondition: Published report, zero votes/flags, expiry in 72 hours.

### F-1.11 — Upload photo
- Screen: Create Report
- Actor: User
- Precondition: Authenticated user; JPEG/PNG/WebP up to 5 MB.
- Main flow: Select image; request constrained signed POST; upload to private S3; submit photo key; server checks ownership/metadata.
- Alternative/error flow: Invalid file or upload failure: reject; retry.
- Postcondition: Private photo linked on successful report creation/edit.

### F-1.12 — Vote on report
- Screen: Community
- Actor: User
- Precondition: Active report by another user; no previous vote.
- Main flow: Choose helpful/not helpful; transaction writes interaction and increments counter; reload list.
- Alternative/error flow: Own/invalid vote: 400; duplicate/inactive: 409.
- Postcondition: One immutable vote recorded; counter updated atomically.

### F-1.13 — View community agreement
- Screen: Community
- Actor: User
- Precondition: Report visible.
- Main flow: Read up/down counts; calculate up/(up+down)*100; display rounded percent and vote count.
- Alternative/error flow: Zero votes: not yet rated.
- Postcondition: Community opinion displayed, not verified safety advice.

### F-1.14 — Flag report
- Screen: Community
- Actor: User
- Precondition: Active report by another user; no previous flag.
- Main flow: Confirm flag; transaction records flag and increments pending counter.
- Alternative/error flow: Own report: 400; duplicate/inactive: 409; cancel: no change.
- Postcondition: Flag pending admin review.

### F-1.15 — Edit report
- Screen: Community / Create Report
- Actor: Author
- Precondition: Own active report.
- Main flow: Open Edit; load record; change fields and optionally photo; validate PATCH; return Community.
- Alternative/error flow: Other author: 403; inactive: 409; validation error: stay on form.
- Postcondition: Updated record; original expiry retained.

### F-1.16 — Delete report
- Screen: Community
- Actor: Author
- Precondition: Own active report.
- Main flow: Click Delete; confirm; DELETE changes status to deleted; refresh.
- Alternative/error flow: Cancel: no change; other author: 403; inactive: 409.
- Postcondition: Hidden from public list; history retained.

### F-1.17 — Expire reports
- Screen: Community / Manage Reports
- Actor: System
- Precondition: Report has expires_at.
- Main flow: At read time compare expires_at with current UTC epoch; exclude expired reports from Community and mark expired for admin.
- Alternative/error flow: Before deadline: report remains visible if published.
- Postcondition: Expired report hidden; not physically deleted.

### F-1.18 — View statistics
- Screen: Admin Dashboard
- Actor: Admin
- Precondition: Authenticated current admin.
- Main flow: GET /admin/stats; list Cognito accounts and scan reports; compute user, block, published, flagged, expired and removed counts.
- Alternative/error flow: Insufficient permission: 403; service error: show message.
- Postcondition: Statistics displayed; no mutation.

### F-1.19 — View users
- Screen: Manage Users
- Actor: Admin
- Precondition: Current admin.
- Main flow: GET /admin/users; combine Cognito directory/group and DynamoDB statuses; show account rows.
- Alternative/error flow: No users: empty table; forbidden: 403.
- Postcondition: User list displayed.

### F-1.20 — Search users
- Screen: Manage Users
- Actor: Admin
- Precondition: User list loaded.
- Main flow: Type name/email; case-insensitive filter on loaded rows.
- Alternative/error flow: No matching users: empty state; clear filter restores list.
- Postcondition: Filtered view; no mutation.

### F-1.21 — Block user
- Screen: Manage Users
- Actor: Admin
- Precondition: Current admin; target exists and is not admin/self.
- Main flow: Select Block; confirm; PATCH status blocked; server validates target; update DynamoDB.
- Alternative/error flow: Cancel: no change; protected target: 403; missing target: 404.
- Postcondition: Module rejects subsequent requests from blocked account.

### F-1.22 — Unblock user
- Screen: Manage Users
- Actor: Admin
- Precondition: Current admin; target is blocked regular user.
- Main flow: Select Unblock; confirm; PATCH status active; refresh list.
- Alternative/error flow: Cancel/protected/missing target: no mutation or error.
- Postcondition: Module access restored with valid authentication.

### F-1.23 — View reports
- Screen: Manage Reports
- Actor: Admin
- Precondition: Current admin.
- Main flow: GET /admin/reports; display statuses, expiry, descriptions and pending flags; filter as needed.
- Alternative/error flow: No matches: empty state; forbidden: 403.
- Postcondition: Admin report list displayed.

### F-1.24 — Remove report
- Screen: Manage Reports
- Actor: Admin
- Precondition: Current admin; report exists and is published.
- Main flow: Select Remove; confirm; PATCH remove; set removed status and flags zero; reload.
- Alternative/error flow: Cancel: no change; missing: 404; invalid status: 409.
- Postcondition: Report removed from community, record retained.

### F-1.25 — Dismiss flags
- Screen: Manage Reports
- Actor: Admin
- Precondition: Current admin; report has pending flags.
- Main flow: Select Dismiss flags; PATCH dismiss_flags; set pending flag count zero; refresh.
- Alternative/error flow: Missing report: 404; failure: show error.
- Postcondition: Report status unchanged; previous flag records retained.

## Team interfaces
- Users, Community & Admin: Salma Mahameed.
- Resorts & Recommendations: feature/resorts-recommendations (see shared feature registry).
- Trips & Alerts: feature/trips-alerts (see shared feature registry).
- Shared contracts are defined in Documentation/Integration; Dashboard switches on when the real page is implemented.

Design specification; deployment and runtime acceptance tests are not claimed complete.
