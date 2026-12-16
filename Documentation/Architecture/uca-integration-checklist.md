# UCA end-to-end test checklist (not yet executed)

| Test | Expected outcome |
|---|---|
| Home opens on desktop/mobile | Header, links, cards and shared CSS visible |
| Register and verify email | Account confirmed; duplicate/malformed input handled |
| Wrong login password | Error, no session |
| Password reset | Email code allows new password |
| Normal login | Community opens; /users/me returns user role |
| Direct Admin page/API as normal user | 403 or protected screen; no admin data |
| Publish report without image | Active report appears |
| Publish with JPG/PNG/WebP | Signed upload works, image visible |
| Reject oversized/unsupported upload | Rejected before publishing |
| Vote from a second account | Counter increments once; duplicate returns 409 |
| Author vote/flag | Rejected |
| Another user's edit/delete | 403 |
| Author edit/delete | Updated report or hidden deleted report |
| Flag from a second account | Flag appears in Admin |
| Dismiss flags/remove | Counter clears/report disappears from community |
| Expired report | Hidden in community; admin history remains |
| Admin login and dashboard | Stats match persisted records |
| Block regular user | Existing ID token denied by /users/me and module API |
| Unblock regular user | Access restored |
| Attempt block admin | 403 |
| Remove admin group membership | Current token cannot perform admin actions |
| Sign out/expired token | Local session removed or request rejected |
| Invalid or missing JWT | API Gateway rejects |
| Shared app integration | Consistent navigation, resort IDs, auth/config, CORS |

Record actual results, dates and screenshots in the team's submission evidence after deployment. Use synthetic data and redact tokens/credentials.
