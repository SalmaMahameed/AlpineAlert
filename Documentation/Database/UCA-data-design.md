# AlpineAlert — Detailed DynamoDB design

Based on the existing UCA Python handlers and SAM template. S = DynamoDB String; N = Number. No SQL foreign keys; logical relationships are checked by application code. The shared template adds Reports.ByResort and Users.ByPresence; no report TTL is configured.

## Users
| Field | Type | Key / requirement | Meaning |
|---|---|---|---|
| user_id | S | PK; required | Immutable Cognito sub |
| name | S | Required after sync | Display name |
| email | S | Required after sync | Cognito email |
| role | S | Required after sync | user | admin; token-derived |
| status | S | Required | active | blocked |
| created_at | N | Required after sync | UTC epoch seconds |

## Reports
| Field | Type | Key / requirement | Meaning |
|---|---|---|---|
| report_id | S | PK; required | UUID |
| author_id | S | Required | Author Cognito sub |
| author_name | S | Required | Display name snapshot |
| resort_id | S | Required | Canonical key in Resorts; ByResort GSI PK |
| resort_name | S | Required | Display-name snapshot from the catalog |
| queue_minutes | N | Optional | Integer 0–600 only on crowd reports |
| category | S | Required | snow | crowd | slope | hazard | other |
| title | S | Required | 1–120 chars |
| description | S | Required | 1–2000 chars |
| photo_key | S | Optional | Private S3 object key |
| status | S | Required | published | removed | deleted |
| created_at | N | Required | UTC epoch seconds |
| updated_at | N | Required | UTC epoch seconds |
| expires_at | N | Required | created_at + 259200 |
| up_votes | N | Required | Nonnegative integer |
| down_votes | N | Required | Nonnegative integer |
| flags | N | Required | Pending flags, nonnegative integer |

## Interactions
| Field | Type | Key / requirement | Meaning |
|---|---|---|---|
| report_id | S | PK; required | Logical reference to Reports |
| actor_key | S | SK; required | vote#sub or flag#sub |
| value | S | Required | up | down | flag |
| created_at | N | Required | UTC epoch seconds |

A user blocked before first login can initially have only user_id and status. Remaining profile attributes are written after successful authenticated sync. Cognito is authoritative for email, identity and group membership; passwords are never stored in DynamoDB.

## Logical ERD

```mermaid
erDiagram
    USERS ||--o{ REPORTS : authors
    REPORTS ||--o{ INTERACTIONS : receives
    USERS ||--o{ INTERACTIONS : performs
    USERS {
      string user_id PK
      string name
      string email
      string role
      string status
      number created_at
    }
    REPORTS {
      string report_id PK
      string author_id
      string author_name
      string resort_id
      string resort_name
      number queue_minutes
      string category
      string title
      string description
      string photo_key
      string status
      number created_at
      number updated_at
      number expires_at
      number up_votes
      number down_votes
      number flags
    }
    INTERACTIONS {
      string report_id PK
      string actor_key SK
      string value
      number created_at
    }
```

One report belongs to one author; one user can write many reports. A report can receive many interactions; each interaction references a user via the sub encoded in actor_key. One user can submit one vote and one flag per report. S3 objects are logically associated via optional photo_key.

## Access patterns
| Operation | Source | Method | Key / condition |
|---|---|---|---|
| Read/sync current user | Users | GetItem consistent + conditional UpdateItem | user_id; deny blocked |
| List community | Reports | Paginated Scan + filter + sort | published and expires_at > now; created_at descending |
| Filter community | Loaded list | Client filter | resort name or ID substring, case-insensitive; API optional ByResort query |
| Read/edit/delete report | Reports | GetItem + conditional UpdateItem | report_id; author, published, expiry |
| Create report | Reports | Conditional PutItem | Unique report_id; zero counters |
| Vote/flag | Reports + Interactions | TransactWriteItems | Composite key report_id + actor_key; conditional counter increment |
| Admin list reports/stats | Reports + Cognito | Paginated Scan + ListUsers | Include removed/deleted/expired; aggregate in Lambda |
| Admin list/search users | Users + Cognito | Scan + ListUsers/ListUsersInGroup; client filter | Join by sub; filter name/email |
| Block/unblock | Users + Cognito | Conditional authorization then UpdateItem | Target user_id; protect admins |
| Image upload/read | S3 | Presigned POST / GET; HeadObject | Owner-prefixed key; private; 5 minute signatures |

## Constraints and design decisions
- 72-hour report lifetime (read-time filtering; no physical deletion); soft removal/deletion retains history.
- Duplicate interaction protection and counter consistency via transaction. Dismissed flags retain their interaction rows; flags counts pending complaints only.
- Photos private in S3, declared MIME JPEG/PNG/WebP, max 5 MB; 30-day object lifecycle. Content scanning is not implemented.
- Unfiltered scans are suitable only for small development data; production needs query-oriented indexes, pagination, retention and cost controls.
- Example data in Data/UCA is synthetic and illustrative only. Demo sub values do not provision Cognito identities; do not import to live AWS unchanged. Dates are fixed; expiry is relative to the actual read time.
