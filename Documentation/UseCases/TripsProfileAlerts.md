# Trips, Profile & Alerts — consolidated scenarios
Owner: Jenny Basa. Based on Jenny's 26-function design. Canonical feature IDs and table/API names follow the shared integration contract. These are planned behaviors, not evidence of implementation. For every authenticated action require active account and verify ownership/membership on the server; on error do not apply unauthorized writes.

| ID | Main flow | Alternative / result |
|---|---|---|
| F-3.1 | Caller reads own profile. | Missing preferences use defaults; show profile. |
| F-3.2 | Validate and update display name. | Invalid/empty name rejected; persisted name survives login. |
| F-3.3 | Select skill level and validate preference weights. | Invalid level/weights rejected; recommendations read saved profile. |
| F-3.4 | List trips and invitations by caller membership. | Empty state offers creation; unrelated trips hidden. |
| F-3.5 | Active owner/member opens trip days and valid proposals. | Foreign access rejected; cancelled trip read-only. |
| F-3.6 | Owner confirms cancellation of unfinished trip. | Cancelled/finished or unauthorized rejected; history retained and future processing stops. |
| F-3.7 | Create personal/group DRAFT with valid dates and OWNER membership atomically. | Invalid dates rejected; saved trip appears for owner. |
| F-3.8 | Owner requests recommendations for a date within trip using Roi's forecast and active profiles. | Missing data reported without false score; does not modify plan. |
| F-3.9 | Owner saves/edits SKI or REST days, validates dates/windows and base_version; activates only complete plan. | Invalid input/stale version rejected; updated plan increments version. |
| F-3.10 | Owner compares current OPEN proposal and votes; rechecks forecast/version; accept updates day atomically, reject closes proposal. | Stale/foreign/closed proposal rejected; only acceptance changes plan. |
| F-3.11 | Owner/member lists members, proposals, votes. | Invitee sees invite summary only; foreign caller denied. |
| F-3.12 | Owner invites registered user to active group trip as INVITED. | Unknown/duplicate invite rejected; shows invite to target. |
| F-3.13 | Invitee accepts/declines valid INVITED membership. | Invalid/cancelled invite rejected; only ACTIVE membership grants full access. |
| F-3.14 | Owner removes non-owner; member leaves self. | Owner cannot remove/leave self; REMOVED/LEFT loses access. |
| F-3.15 | Active member/owner proposes alternative for future day and reason. | Invalid/identical/stale candidate rejected or unavailable inputs labeled; OPEN proposal stored. |
| F-3.16 | Active member votes FOR/AGAINST once, replace before decision. | Closed/stale/foreign vote rejected; voting never changes plan itself. |
| F-3.17 | Save selected alert types and validated nonnegative thresholds. | Invalid threshold rejected; next processing uses latest saved settings. |
| F-3.18 | Set or clear watch_enabled for existing resort. | Unknown resort rejected; Favorites shares same state; presence unaffected. |
| F-3.19 | Manually check in or clear; active resort and expiry saved on Users. | New site replaces prior, expired ignored; only active presence escalates alert. |
| F-3.20 | Verified email requests filtered SNS subscription; wait for confirmation/filter; disabling suppresses future publishing and unsubscribes. | Pending/failure leaves in-app alerts; only active verified subscription receives mail. |
| F-3.21 | Read owned notifications newest first with severity/read filters. | Empty list shown; other users' alerts never returned. |
| F-3.22 | Read owned notification details and link if authorized. | Stale proposal/foreign trip shown as unavailable; no plan mutation. |
| F-3.23 | Set read_at once for owned notification. | Missing/foreign rejected; repeated read is idempotent. |
| F-3.24 | Roi scheduled fetch stores changed Forecasts; Jenny stream router emits versioned SQS event. | Failed fetch retains previous forecast; unchanged version not routed. |
| F-3.25 | Consumer finds affected future active trip days, rechecks membership, forecasts, thresholds/preferences and asks shared recommendation logic for alternative. | No viable alternative: impact alert only. No actual impact: no proposal; current plan unchanged. |
| F-3.26 | Deduplicate recipients (watch, presence, trip), classify severity, conditional write notification, publish opt-in SNS email. | Retry transient failure, DLQ after limit; duplicate event doesn't duplicate in-app notification, email delivery best effort. |
