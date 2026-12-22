# Users, Community & Admin checks

## Offline results on 22 December 2026

Run the commands in [UCA deployment and testing](UCA-deployment.md#test) from the repository root. The browser suite uses a new isolated Chromium context for each test. Test accounts and report changes disappear when the context closes.

| Check | Local result |
|---|---|
| Python unit tests | 24 UCA tests, 9 shared contract tests and 5 handoff tests passed |
| Browser scenarios | 19 tests passed with mocked HTTP responses |
| Layout and local navigation | All 8 screens at widths 320, 390, 768, 1200 and 1440 px passed page width and link checks with long test data |
| Additional layout review | 56 views across 8 screens at 390, 720, 721, 768, 1050, 1051 and 1280 px passed width, label and image checks |
| JavaScript parsing | All 8 files in ClientSide/JS passed node --check |

The browser suite checks registration and verification, reset, login, expiry, access restrictions, logout and Back, resort filtering, sorting, report creation, upload requests, editing, voting, flagging, deletion, report moderation and account access changes. The tests include failed list reads, retried reads without duplicate writes, and report details including zero queue minutes. The tests use a synthetic file for upload and do not verify delivery by S3. The width checks simulate viewports in Chromium with fallback fonts. Real devices and live cloud services remain separate checks.

## Cross-module checks before integration

The browser tests use a small protected page fixture. Separately, a local overlay of the dashboard HTML and JS from the resorts branch at `5bc9ff9` exercised sign-in, dashboard data, a round trip through Community, guest access, sign-out, admin precedence and session expiry. The HTTP responses were simulated. No dashboard source was added to this branch.

| Shared scenario | Covered locally | Still needed with the team |
|---|---|---|
| INT-01: sign-in | Both API call styles use one browser token. An unsuccessful account check stops dashboard requests. | Merge the dashboard and implement its service before switching the landing page. |
| INT-02: blocking | A 403 on a protected action rechecks the account. Account denial ends the session, while a denied action alone keeps the active session. | Test a block from a second browser against each live module. |
| INT-03 / INT-04: resort reports | Catalog IDs, multi-page resort index reads, stale entries and queue limits are covered. | Confirm the recommendations service uses the eligible queue records. |
| INT-05: profile | Login preserves edited name, preferences and presence fields in the shared profile. | Repeat after a real profile edit in the trips/profile module. |

Keep `userLandingPage` set to `community.html` in this branch. After the integrated site has a working `dashboard.html`, all linked screens and `GET /dashboard`, set it to `dashboard.html` in `uca-config.js` and verify navigation in both directions. Administrators still land on Admin Dashboard.

## Design review and team handoff

The [Figma reference](https://www.figma.com/design/yTlFFpyk2MopJDBVo0M1lZ) provides the screen structure. The [feature registry](../UseCases/FeatureRegistry.md) and [shared contract](../Integration/Shared-Contract.md) define the supported actions.

| Screens | Implementation and remaining checks |
|---|---|
| Home | Mountain banner, three feature groups and working signup link. Keep How It Works for F-1.1. Add links to other modules only once those pages exist on the integrated branch. |
| Login and Register | Separate verification and recovery steps. Administrator access follows the verified account role. Regular users land on Community until the Dashboard is integrated. |
| Community and Create Report | Filter by name or ID and sort by date or helpful votes. The form accepts a catalog resort ID, optional queue minutes for crowds and an optional photo. The server assigns the timestamp. |
| Admin Dashboard | Six counters match GET /admin/stats. Recent flagged reports open the filtered moderation list. |
| Manage Reports | Filter by resort and status. Review author, category and reported queue time before acting. Expired is derived from published reports. Actions remove a report or dismiss its flags. The API has no approval or archive action. |
| Manage Users | Search by name or email. Block and unblock ordinary users after confirmation. Role editing is outside F-1.19 to F-1.22. |

Screen structure was available for all eight designs. Visual references were available for Home, Community, Manage Reports and Manage Users. Direct comparison to all original Figma frames is pending. Check Login, Register, Create Report and Admin Dashboard first. Confirm cross-module navigation after integration.

## Live AWS acceptance checklist

The following cases are pending on a deployed stack. Record evidence separately from the local tests.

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
