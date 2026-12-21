# Shared logical ERD (proposed)

DynamoDB implements key-based access rather than relational foreign keys; these are logical relationships. See Shared-Contract.md for data types, keys, indexes, ownership, and explicit constraints.

```mermaid
erDiagram
    USERS ||--o{ REPORTS : authors
    RESORTS ||--o{ REPORTS : receives
    REPORTS ||--o{ INTERACTIONS : has
    USERS ||--o{ INTERACTIONS : submits
    RESORTS ||--o{ FORECASTS : has
    USERS ||--o{ TRIPS : owns
    TRIPS ||--o{ TRIP_MEMBERS : has
    USERS ||--o{ TRIP_MEMBERS : joins
    TRIPS ||--o{ TRIP_DAYS : contains
    RESORTS o|--o{ TRIP_DAYS : ski_site
    TRIPS ||--o{ PROPOSALS : has
    TRIP_DAYS ||--o{ PROPOSALS : targets
    PROPOSALS ||--o{ VOTES : receives
    USERS ||--o{ VOTES : casts
    USERS ||--o| ALERT_SETTINGS : configures
    USERS ||--o{ ALERT_TARGETS : watches
    RESORTS ||--o{ ALERT_TARGETS : watched_by
    RESORTS o|--o{ USERS : optional_presence
    USERS ||--o{ NOTIFICATIONS : receives
    RESORTS ||--o{ NOTIFICATIONS : concerns
    TRIPS o|--o{ NOTIFICATIONS : optional_trip
    PROPOSALS o|--o{ NOTIFICATIONS : optional_alternative
```

- Users: user_id. Reports: report_id + ByResort. Interactions: report_id/actor_key.
- Resorts: resort_id. Forecasts: resort_id/slot_utc; stream enabled.
- Trips: trip_id. TripMembers: trip_id/user_id + ByUser. TripDays: trip_id/day_date + ByResortDay for SKI.
- Proposals: trip_id/proposal_id. Votes: proposal_id/user_id.
- AlertSettings: user_id. AlertTargets: resort_id/user_id + ByTargetUser. Notifications: user_id/notification_id + ByCreated.
- Users.ByPresence indexes an optional active resort and expiry; one current manual presence per user.
