# AlpineAlert — shared integration contract v1
Status: proposed integrated baseline, 21 December 2026. Review as a group before deploying. Salma Mahameed (UCA), Roi Gisman (Resorts & Recommendations), Jenny Basa (Trips, Profile & Alerts).
Sources: the UCA functional specification and existing code, Roi's Features & Use Cases and Database Design PDFs, Jenny's Trips/Profile/Alerts design. This contract supersedes conflicting names and keys in the individual drafts. No claim is made that AWS or the unimplemented modules are running.

## 1. Non-negotiable common interfaces

- One AWS account/region for integration, one Cognito user pool and public app client, one HTTP API Gateway, one set of physical DynamoDB tables, one config. Keep a separate account clean for installation verification.
- One identifier: `user_id` is the verified Cognito `sub`; never accept it as a replacement for the authenticated actor. `resort_id` is a stable lowercase ASCII slug, e.g. `val-thorens` (example identifier, not seeded live data). Never store a free-form resort name as a key.
- Use snake_case across DynamoDB, API JSON and query parameters. UUID/slug identifiers are strings; timestamps are UTC Unix seconds (number); trip dates are local `YYYY-MM-DD` strings with IANA `time_zone`.
- Account `role`: user/admin; `status`: active/blocked. Skill `ski_level`: BEGINNER/INTERMEDIATE/ADVANCED. All other enum values are documented below; do not invent aliases.
- Cognito owns credentials and verified email and group membership (admins). DynamoDB owns name and skier preferences; auth initializes name only once. Role is a cached display hint, not permission to bypass server authorization. When reusing Common/uca_core.py, bind UCA_USERS_TABLE, UCA_REPORTS_TABLE, UCA_INTERACTIONS_TABLE, ALPINE_RESORTS_TABLE, UCA_PHOTOS_BUCKET, UCA_POOL_ID and UCA_CLIENT_ID to the existing shared resources (the helper initializes table handles at import; permissions still stay least-privilege). All protected Lambdas must check the JWT authorizer claims and the current Users status via Common/uca_core.py actor_from(event); call require_admin for administrator-only actions. API Gateway must validate JWT signature, issuer, audience and expiry. Do not trust browser checks, token contents without Gateway validation, or GSI reads for permission decisions. SQS handlers are not browser endpoints; validate event origin, data, recipient status and current trip membership before actions.
- Error contract: JSON `{"message":"human readable error"}`. 400 invalid input, 401 invalid/missing token, 403 blocked or unauthorized ownership/admin, 404 missing entity, 409 conflict/version mismatch, 500 unexpected. List responses `{"items":[]}`. Timestamps, units and null conventions match the API schema. No fabricated weather or score when data is missing; include availability/staleness and show unavailable in UI.
- Reuse ClientSide/JS/uca-config.js (window.AlpineConfig), uca-api.js (window.AlpineAlert, same UCA session/token), uca-session.js (window.alpineReady; existing ucaReady alias). Load config, API, layout, session before page script. Protected pages use IDs auth-loading, protected-content, message, logout, account-name, admin-nav and main[data-admin]. Only one sessionStorage token, never store credentials. Link to dashboard.html after Roi implements real screen; until then Community is the deliberate fallback. No demo login or fake data on protected pages.
- Each code file/function should reference the relevant F-* identifiers from FeatureRegistry.md. Every developer alters only their routes and tables, via PR; no parallel production deployments of separate copies of Cognito, tables or API.

## 2. DynamoDB data dictionary

See Shared-ERD.md for logical relationships. The canonical keys and GSIs are machine-readable in TableKeys.json and implemented by Infrastructure/uca-template.yaml. All tables use on-demand billing. The suffix TableName in stack outputs returns the actual physical table name. Do not hardcode names. S=string, N=number, B=boolean, M=map, L=list. Non-key attributes are enforced by Lambda. Field named optional may be absent. No automatic cascades; logical relations are validated by the application.

| Table / owner | PK / SK | Required non-key fields; optional when noted |
|---|---|---|
| Users / Salma (Jenny owns profile/presence fields) | user_id S / — | name S, email S, role S, status S, created_at N; ski_level S optional; preferences M optional (see below), updated_at N optional; present_resort_id S + present_until N optional together. ByPresence (present_resort_id/present_until), query unexpired and recheck source; removal clears both fields. |
| Reports / Salma | report_id S / — | author_id S, author_name S, resort_id S, resort_name S snapshot from catalog, category S snow/crowd/slope/hazard/other, title S, description S, status S published/removed/deleted, created_at/updated_at/expires_at N, up_votes/down_votes/flags N; optional queue_minutes N integer 0–600 only category crowd; photo_key S optional. ByResort (resort_id/created_at). |
| Interactions / Salma | report_id S / actor_key S | actor_key vote#user_id or flag#user_id, value up/down/flag, created_at N. Atomic transaction with report counters; one vote and one flag. |
| Resorts / Roi | resort_id S / — | name S, country S, region S, time_zone S, supported_levels L of S, active B; latitude N, longitude N optional for synthetic fixtures, required before weather ingestion. Metadata only; hourly forecasts are not embedded. |
| Forecasts / Roi | resort_id S / slot_utc N | version N positive, fetched_at N, source S; temp_c N, fresh_snow_cm N, wind_kmh N, visibility_m N optional when data absent; observation/forecast kind S (FORECAST/OBSERVATION), optional valid_from/valid_to N. NEW_AND_OLD_IMAGES stream. Each slot is a UTC hour; actual observations must be labeled and never fabricated from predictions. |
| Trips / Jenny | trip_id S / — | owner_id S, title S, trip_type S PERSONAL/GROUP, start_date/end_date S, time_zone S, status S DRAFT/ACTIVE/CANCELLED, version N positive, created_at/updated_at N. |
| TripMembers / Jenny | trip_id S / user_id S | role S OWNER/MEMBER; member_status S INVITED/ACTIVE/DECLINED/LEFT/REMOVED; updated_at N. ByUser (user_id/trip_id). |
| TripDays / Jenny | trip_id S / day_date S | activity S SKI/REST, updated_at N; SKI requires resort_id S, start_utc/end_utc N, day_trip_key S = day_date#trip_id, optional score N 0–100. REST omits those fields. ByResortDay (resort_id/day_trip_key), sparse. |
| Proposals / Jenny | trip_id S / proposal_id S | day_date S, base_version N positive, source S FORECAST/MEMBER, created_by S (system or user_id), candidate M activity/resort_id/start_utc/end_utc/score as for days, forecast_refs L of resort_id/slot_utc/version, reason S, status S OPEN/ACCEPTED/REJECTED, created_at N, decided_at N optional. proposal_id globally unique. |
| Votes / Jenny | proposal_id S / user_id S | trip_id S, choice S FOR/AGAINST, updated_at N. Active member, one current vote; may replace until closed. |
| AlertSettings / Jenny | user_id S / — | fresh_snow_enabled/deterioration_enabled/trip_impact_enabled B, fresh_snow_min_cm/wind_max_kmh/visibility_min_m N nonnegative, email_state S DISABLED/PENDING/ACTIVE, updated_at N; optional subscription_arn S, filter_ready_at N, email_endpoint_hash S (server only, never return to browser). |
| AlertTargets / Jenny (Roi also reads/uses API) | resort_id S / user_id S | watch_enabled B, updated_at N. ByTargetUser (user_id/resort_id). watch_enabled=true is BOTH favorite and followed resort by agreement, no duplicate favorite list; turning off does not clear current presence. |
| Notifications / Jenny | user_id S / notification_id S | type S FRESH_SNOW/DETERIORATION/TRIP_IMPACT; severity S INFO/WARNING/HIGH; resort_id S, slot_utc N, title S, message S, created_at N; created_key S = zero-padded epoch 12 digits#notification_id; optional trip_id/proposal_id/read_at; email_status S NOT_REQUESTED/PENDING/SENDING/PUBLISHED, lease_until N and sns_message_id S optional server-only. ByCreated (user_id/created_key). |

### Profile and recommendation preferences

Default profile: ski_level INTERMEDIATE; preferences may be absent until user enters them. `preferences`: preferred_trails (BLUE_RED/BLACK/ALL), preferred_snow (FRESH_POWDER/GROOMED), wind_tolerance (LOW/MODERATE/HIGH), weights {snow,wind,visibility} nonnegative finite numbers summing to 1 (default equal within tolerance). Preserve unspecified preferences on PATCH; never overwrite with Cognito claims. Roi uses these inputs plus trail compatibility and valid reported queue measurements. Recommendation output contains score 0–100 or null when essential data missing, component_scores map, reason, available boolean, window_start_utc/window_end_utc (optional), forecast version timestamps. Group scoring uses active members only and checks access; report votes are community agreement, not verified conditions. No score establishes that skiing is safe.

### Access patterns and ownership

- /users/me uses a consistent Users GetItem/conditional update; admin checks current group membership. /users/me PATCH must whitelist name, ski_level, preferences; no role/status/presence modification. User-level check-in endpoint writes or clears the two presence attributes together; one active resort per user, expiry enforced at read time. Presence is manual, never GPS tracking. Choose explicit fixed 8-hour check-in for first release (team may revise).
- GET /reports?resort_id uses Reports.ByResort; always filter status=published and expires_at>now. Roi uses only crowd reports with queue_minutes and displays missing queue as unknown. Do not treat absent as zero. Use recent unexpired reports only; exclude flagged reports from automated ranking until reviewed (use Community.uca_reports.rankable_queue_reports(resort_id), which rechecks base rows and excludes flagged reports). Community still exposes valid reports for manual review. Add query-oriented indexes/pagination if scale increases.
- Forecasts query by resort_id and numeric slot range. Version changes only if weather values/kind change; fetched_at can refresh without a semantic version increase. Do not trigger alerts on timestamp-only changes.
- Trips created with OWNER membership in one transaction. ByUser then consistent reads for membership; owner modifies, active member sees/proposes/votes, invited can see invitation summary only. On plan or membership change, increment version; reject stale base_version. REST days omit resort index keys. Recheck source records after GSI query.
- AlertTargets ByTargetUser produces favorites/monitoring for Dashboard and settings. Query by resort_id for watchers. Users.ByPresence with present_until>now finds present users. Deduplicate recipients with trip members. Do not write Favorites into Users.
- Notifications query ByCreated descending; read_at set once via conditional update. Stable notification ID and conditional put prevent duplicate in-app records. Never assume email exactly-once delivery; do not send until approved subscription/filter is ready. Check SNS permission/availability in AWS Academy before enabling email.
- All membership, profile, report and alert writes must derive caller identity from shared auth. Use consistent source reads and DynamoDB conditions/transactions where concurrent changes matter.

## 3. Cross-module API and navigation contract

See ../API/AlpineAlert.openapi.json for the complete route list, typed body/response schemas, feature IDs, owner, and implementation status. The 14 UCA endpoints and 2 baseline catalog GET endpoints are implemented in code on the integration branch; all other routes are planned, not deployed and not stubbed as successes. Cognito's registration, confirmation, recovery and login remain direct calls from the frontend (not new HTTP API routes). One route/verb can belong to only one Lambda event mapping.

| Consumer | Provider | Data / interface |
|---|---|---|
| All protected pages | Salma | GET /users/me, shared JWT/session, current block check |
| Salma / Create Report | Roi | GET /resorts, resort_id selected from actual catalog, GET /resorts/{resort_id} |
| Roi / Recommendations | Salma | GET /reports?resort_id=… (visible active reports, queue_minutes optional); in-server query for ranking with flags excluded |
| Roi / Recommendations | Jenny | GET /users/me profile fields; group input restricted to actual active members |
| Jenny / Trip Planner | Roi | GET /resorts, GET /resorts/{resort_id}/forecast, POST /recommendations |
| Roi / Dashboard, Favorites | Jenny | GET /users/me/targets, PATCH /users/me/targets/{resort_id}, GET /trips, GET /notifications |
| Roi / Resort Details | Jenny | PATCH /users/me/presence; no duplicate check-in state |
| Jenny / Alerts engine | Roi | Forecasts Streams -> SQS event (below), current forecast query; shared recommendation computation |
| Jenny / My Profile | Salma | PATCH /users/me (Jenny implements editable profile fields; role/status remain Salma's responsibility) |

All pages live under ClientSide/HTML and share the style system. Planned routes:
- Salma: home.html, login.html, register.html, community.html, create-report.html, admin-dashboard.html, manage-reports.html, manage-users.html.
- Roi: dashboard.html, explore-resorts.html, resort-details.html?resort_id=..., resort-comparison.html?resort_ids=id1,id2, favorites.html, recommendations.html.
- Jenny: my-profile.html, my-trips.html, trip-planner.html?resort_id=...&start_date=...&end_date=...&trip_type=PERSONAL, group-trip.html?trip_id=..., alert-settings.html, notifications.html.
- Resort Details can open community.html and create-report.html?resort_id=...; URL params are hints and must be validated server-side. For editing a report keep existing create-report.html?id=report_id.
- Notifications deep-link to resort-details or group-trip only after permission check; no access based solely on URL.
- Temporary Community landing until dashboard.html is present; set AlpineConfig.userLandingPage to dashboard.html only after testing. Each owner adds their screen links and verifies responsive behavior. Do not link preview pages as a working feature.

## 4. Forecast event handoff

Roi owns fetching Open-Meteo, validating units, storing normalized Forecasts and updating version on semantic change; Jenny owns stream router and SQS processing, alternative computation with Roi's scoring, notification persistence and SNS. A single EventBridge schedule triggers fetch in final template; do not schedule the same work twice.

Example event for development (synthetic):
```json
{"event_type":"forecast.changed.v1","event_id":"demo-resort-a#1800000000#2","resort_id":"demo-resort-a","slot_utc":1800000000,"version":2}
```
The stream router ignores REMOVE events and same-version changes. Consumer verifies version/current data, finds affected SKI days and watched/present users; use proposal base_version and conditional notification writes. SQS at-least-once: retry failures, DLQ, log non-sensitive identifiers. Do not automatically change a user's trip; owner accepts valid proposal after rechecking source forecasts. SNS email filtering is opt-in and requires verified address and confirmed subscription. No email until SNS subscription filter has propagated. Repeated events must not duplicate notices; SNS delivery may still repeat, handle best effort.

## 5. Current implementation and next work

This branch integrates the contracts and existing UCA code. Infrastructure/uca-template.yaml provisions one Cognito pool, one HTTP API, one UCA Lambda, 13 shared tables (forecast stream enabled), private report S3. It does NOT yet provision Roi/Jenny Lambda functions, EventBridge schedules, SQS/DLQ/SNS consumers, CloudFront or site hosting. Their owners extend this same template using new logical IDs and least-privilege IAM. Do not deploy extra independent templates as the final system.

- Salma: review updated UCA fields/authorization, real browser and deployed AWS tests, final UI integration and admin.
- Roi: replace/extend the two catalog GET routes **without duplicate event registrations**, seed 3–5 verified resort metadata entries, implement forecast/recommendation/comparison/dashboard services, add routes to the existing HTTP API.
- Jenny: implement remaining profile/trip/target/presence/notification endpoints, event routing + queues and alerts, with per-function IAM and corresponding stack bindings. Use common table keys, not a second Users table.
- All: review this proposal, run offline tests, update branch and PR, install in one dev account, deploy/check all contracts, then merge and test clean install. No actual AWS resources were created by this integration commit.

Compatibility: original UCA report field resort is now resort_id + resort_name. No active deployed migration was verified; if data was deployed separately, stop and migrate/backfill with a reviewed ID mapping before turning on ByResort queries. Old report records need canonical keys before being included in the GSI. Existing sample data has been updated, and sample catalog entries are deliberately fictional. Never import demo user IDs into Cognito or describe example data as real conditions.
