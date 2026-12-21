# Users, Community & Admin — functional scope

Shared feature identifiers: F-1.1–F-1.25. See the shared feature registry.

| ID | Actor | Use case | Expected result |
|---|---|---|---|
| F-1.1 | Visitor | View Home | Features and links to authentication are shown. |
| F-1.2 | Visitor | Register | Cognito creates an unconfirmed account. |
| F-1.3 | Visitor | Verify email | Cognito verifies a valid email code; resend is available. |
| F-1.4 | User | Sign in | Cognito returns an ID token; /users/me checks access. |
| F-1.5 | User | Reset password | A valid email reset code allows a new password. |
| F-1.6 | User | Sign out | The module clears the browser session. |
| F-1.7 | User/Admin | Check role | The API validates identity and admin group. |
| F-1.8 | User | View reports | Only active, published reports are shown. |
| F-1.9 | User | Filter reports | Client filters by resort name or ID. |
| F-1.10 | User | Create report | Valid title, category, resort and description are saved. |
| F-1.11 | User | Upload photo | A permitted image is uploaded via a short-lived S3 POST. |
| F-1.12 | User | Vote on report | One helpful/not-helpful vote per non-author. |
| F-1.13 | User | View agreement | Up votes divided by total votes; no rating before votes. |
| F-1.14 | User | Flag report | One flag per non-author for admin review. |
| F-1.15 | Author | Edit report | Only the author of an active report can edit it. |
| F-1.16 | Author | Delete report | Report status changes to deleted; it disappears from community. |
| F-1.17 | System | Expire reports | Reports disappear from community after 72 hours. |
| F-1.18 | Admin | View statistics | Counts for users, reports, flags and blocked accounts. |
| F-1.19 | Admin | View users | Cognito directory combined with application status. |
| F-1.20 | Admin | Search users | Filter by name or email. |
| F-1.21 | Admin | Block user | Module API denies blocked users, even with a valid token. |
| F-1.22 | Admin | Unblock user | Restore module access. |
| F-1.23 | Admin | View reports | Admin sees reports including expired and removed items. |
| F-1.24 | Admin | Remove report | Set status to removed and clear pending flag count. |
| F-1.25 | Admin | Dismiss flags | Clear pending flag count without removing the report. |

Community agreement is not verified safety information. Official resort and avalanche guidance must take precedence.

## Decisions pending team agreement
- 72-hour report lifetime; 5 MB image limit; one immutable vote and flag per account per report.
- A dismissed flag is not eligible to be re-submitted by the same account for the same report.
- Reports are soft-deleted and retained for moderation; report photos expire after 30 days.
- Reports use a validated resort_id from GET /resorts; optional queue_minutes for crowd reports.
- A blocked account is denied by this module; other modules must apply the same server-side status check.
