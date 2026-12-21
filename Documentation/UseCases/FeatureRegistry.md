# AlpineAlert — shared feature registry

67 function IDs before consolidation of shared implementations. Keep every feature ID; where two UI actions share the same endpoint, document both IDs in that handler. Detailed UCA scenarios remain in UCA-functional-spec.md. Consolidated scenarios are in ResortsRecommendations.md and TripsProfileAlerts.md, based on the supplied planning documents; this table is the shared implementation/traceability index. Status is source-level only, not AWS-tested.

## Module 1: Salma Mahameed — Users, Community & Admin

| ID | Previous ID | Screen/area | Function | Implementation reference |
|---|---|---|---|---|
| F-1.1 | UC-01 | Home | View public home | home.html |
| F-1.2 | UC-02 | Register | Register account | Cognito SignUp |
| F-1.3 | UC-03 | Register | Verify email | Cognito ConfirmSignUp / ResendConfirmationCode |
| F-1.4 | UC-04 | Login | Sign in | Cognito InitiateAuth + GET /users/me |
| F-1.5 | UC-05 | Login | Recover password | Cognito ForgotPassword / ConfirmForgotPassword |
| F-1.6 | UC-06 | Protected pages | Sign out | Shared browser session |
| F-1.7 | UC-07 | Protected pages | Check role and active status | Common/uca_core.py |
| F-1.8 | UC-08 | Community | View current reports | GET /reports |
| F-1.9 | UC-09 | Community | Filter reports by resort | GET /reports?resort_id=… / client filter |
| F-1.10 | UC-10 | Create Report | Create report | POST /reports |
| F-1.11 | UC-11 | Create Report | Upload photo | POST /reports/upload |
| F-1.12 | UC-12 | Community | Vote on report | POST /reports/{report_id}/vote |
| F-1.13 | UC-13 | Community | View community agreement | up_votes / total votes |
| F-1.14 | UC-14 | Community | Flag report | POST /reports/{report_id}/flag |
| F-1.15 | UC-15 | Community / Create Report | Edit own report | PATCH /reports/{report_id} |
| F-1.16 | UC-16 | Community | Delete own report | DELETE /reports/{report_id} |
| F-1.17 | UC-17 | Community / Manage Reports | Expire reports | expires_at > now |
| F-1.18 | UC-18 | Admin Dashboard | View statistics | GET /admin/stats |
| F-1.19 | UC-19 | Manage Users | View users | GET /admin/users |
| F-1.20 | UC-20 | Manage Users | Search users | Client filter |
| F-1.21 | UC-21 | Manage Users | Block user | PATCH /admin/users/{user_id} |
| F-1.22 | UC-22 | Manage Users | Unblock user | PATCH /admin/users/{user_id} |
| F-1.23 | UC-23 | Manage Reports | View all reports | GET /admin/reports |
| F-1.24 | UC-24 | Manage Reports | Remove report | PATCH /admin/reports/{report_id} |
| F-1.25 | UC-25 | Manage Reports | Dismiss flags | PATCH /admin/reports/{report_id} |

## Module 2: Roi Gisman — Resorts & Recommendations

| ID | Previous ID | Screen/area | Function | Implementation reference |
|---|---|---|---|---|
| F-2.1 | F-2.1 | Dashboard | Display personal KPIs | GET /dashboard |
| F-2.2 | F-2.2 | Dashboard | Display recommended resorts | GET /dashboard / POST /recommendations |
| F-2.3 | F-2.3 | Dashboard | Display weather warning and forecast chart | GET /dashboard |
| F-2.4 | F-2.4 | Dashboard | Quick navigation | Dashboard links |
| F-2.5 | F-2.5 | Explore Resorts | Search and filter resorts | GET /resorts; POST /recommendations |
| F-2.6 | F-2.6 | Explore Resorts | Select resorts for comparison | resort-comparison.html?resort_ids=… |
| F-2.7 | F-2.7 | Resort Details | Show current and hourly conditions | GET /resorts/{resort_id}/forecast |
| F-2.8 | F-2.8 | Resort Details | Manage favorite | PATCH /users/me/targets/{resort_id} (Jenny owns write) |
| F-2.9 | F-2.9 | Resort Details | Check in / plan / compare | PATCH /users/me/presence; navigation |
| F-2.10 | F-2.10 | Resort Details | Display historical snowfall | GET /resorts/{resort_id}/forecast |
| F-2.11 | F-2.11 | Resort Comparison | Compare resorts | POST /recommendations |
| F-2.12 | F-2.12 | Resort Comparison | Choose best match | POST /recommendations; detail link |
| F-2.13 | F-2.13 | Favorites | View and manage saved resorts | GET /users/me/targets; PATCH target |
| F-2.14 | F-2.14 | Favorites | Compare saved resorts | POST /recommendations |
| F-2.15 | F-2.15 | Recommendations | Calculate ranked personalized recommendations and windows | POST /recommendations |
| F-2.16 | F-2.16 | Recommendations | Navigate from recommendation to trip planning | trip-planner.html?resort_id=… |

## Module 3: Jenny Basa — Trips, Profile & Alerts

| ID | Previous ID | Screen/area | Function | Implementation reference |
|---|---|---|---|---|
| F-3.1 | F01 | My Profile | View profile | GET /users/me |
| F-3.2 | F02 | My Profile | Edit display name | PATCH /users/me |
| F-3.3 | F03 | My Profile | Set ski level and preferences | PATCH /users/me |
| F-3.4 | F04 | My Trips | List trips and invitations | GET /trips |
| F-3.5 | F05 | My Trips | View trip details | GET /trips/{trip_id} |
| F-3.6 | F06 | My Trips | Cancel trip | PATCH /trips/{trip_id} |
| F-3.7 | F07 | Trip Planner | Create trip | POST /trips |
| F-3.8 | F08 | Trip Planner | Get recommendations | POST /recommendations (Roi API) |
| F-3.9 | F09 | Trip Planner | Save/edit trip plan | PATCH /trips/{trip_id}; PATCH trip day |
| F-3.10 | F10 | Trip Planner | Accept or reject alternative | PATCH /trips/{trip_id}/proposals/{proposal_id} |
| F-3.11 | F11 | Group Trip | View members and alternatives | GET /trips/{trip_id} |
| F-3.12 | F12 | Group Trip | Invite friend | POST /trips/{trip_id}/members |
| F-3.13 | F13 | Group Trip | Accept or decline invitation | PATCH /trips/{trip_id}/members/{user_id} |
| F-3.14 | F14 | Group Trip | Remove member or leave | PATCH /trips/{trip_id}/members/{user_id} |
| F-3.15 | F15 | Group Trip | Propose alternative | POST /trips/{trip_id}/proposals |
| F-3.16 | F16 | Group Trip | Vote on alternative | PATCH /trips/{trip_id}/proposals/{proposal_id}/vote |
| F-3.17 | F17 | Alert Settings | Manage alert rules | GET/PATCH /users/me/alert-settings |
| F-3.18 | F18 | Alert Settings | Manage watched resorts | GET/PATCH /users/me/targets |
| F-3.19 | F19 | Alert Settings | Check in or clear presence | PATCH /users/me/presence |
| F-3.20 | F20 | Alert Settings | Manage email alerts | PATCH /users/me/alert-settings/email |
| F-3.21 | F21 | Notifications | View notifications | GET /notifications |
| F-3.22 | F22 | Notifications | View notification details | GET /notifications/{notification_id} |
| F-3.23 | F23 | Notifications | Mark as read | PATCH /notifications/{notification_id} |
| F-3.24 | F24 | Background | Ingest forecast change | EventBridge fetch (Roi); Forecasts Streams router (Jenny) |
| F-3.25 | F25 | Background | Compute proposed alternative | SQS + Lambda; shared recommendation logic |
| F-3.26 | F26 | Background | Create/send notifications | SQS, Notifications, SNS |

