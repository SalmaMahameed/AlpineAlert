# Users, Community & Admin — functional scope

Draft for coordination with the team. UC numbering is local to this module and must be reconciled before merging.

| ID | Actor | Use case | Expected result |
|---|---|---|---|
| UC-01 | Visitor | View Home | Features and links to authentication are shown. |
| UC-02 | Visitor | Register | Cognito creates an unconfirmed account. |
| UC-03 | Visitor | Verify email | Cognito verifies a valid email code; resend is available. |
| UC-04 | User | Sign in | Cognito returns an ID token; /users/me checks access. |
| UC-05 | User | Reset password | A valid email reset code allows a new password. |
| UC-06 | User | Sign out | The module clears the browser session. |
| UC-07 | User/Admin | Check role | The API validates identity and admin group. |
| UC-08 | User | View reports | Only active, published reports are shown. |
| UC-09 | User | Filter reports | Client filters by resort name or ID. |
| UC-10 | User | Create report | Valid title, category, resort and description are saved. |
| UC-11 | User | Upload photo | A permitted image is uploaded via a short-lived S3 POST. |
| UC-12 | User | Vote on report | One helpful/not-helpful vote per non-author. |
| UC-13 | User | View agreement | Up votes divided by total votes; no rating before votes. |
| UC-14 | User | Flag report | One flag per non-author for admin review. |
| UC-15 | Author | Edit report | Only the author of an active report can edit it. |
| UC-16 | Author | Delete report | Report status changes to deleted; it disappears from community. |
| UC-17 | System | Expire reports | Reports disappear from community after 72 hours. |
| UC-18 | Admin | View statistics | Counts for users, reports, flags and blocked accounts. |
| UC-19 | Admin | View users | Cognito directory combined with application status. |
| UC-20 | Admin | Search users | Filter by name or email. |
| UC-21 | Admin | Block user | Module API denies blocked users, even with a valid token. |
| UC-22 | Admin | Unblock user | Restore module access. |
| UC-23 | Admin | View reports | Admin sees reports including expired and removed items. |
| UC-24 | Admin | Remove report | Set status to removed and clear pending flag count. |
| UC-25 | Admin | Dismiss flags | Clear pending flag count without removing the report. |

Community agreement is not verified safety information. Official resort and avalanche guidance must take precedence.

## Decisions pending team agreement
- 72-hour report lifetime; 5 MB image limit; one immutable vote and flag per account per report.
- A dismissed flag is not eligible to be re-submitted by the same account for the same report.
- Reports are soft-deleted and retained for moderation; report photos expire after 30 days.
- Resort is a string until the shared resort IDs/validation API is agreed.
- A blocked account is denied by this module; other modules must apply the same server-side status check.
