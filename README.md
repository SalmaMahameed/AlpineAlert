# AlpineAlert
Smart ski trip planning and alert system built on AWS Serverless Architecture.

## Project structure
- `ClientSide/` — HTML, CSS, JavaScript and images.
- `ServerSide/` — Python Lambda modules and shared utilities.
- `Infrastructure/` — infrastructure definitions and deployment scripts.
- `Data/` — non-sensitive seed and sample data.
- `Tests/` — unit and integration tests.
- `Documentation/` — architecture, UI, use cases, API, database and risks.

## Team workflow
- `main`: integrated stable version.
- `feature/users-community-admin`: users, authentication, community and admin.
- `feature/resorts-recommendations`: resorts, forecasts and recommendations.
- `feature/trips-alerts`: trips, groups, profile and alerts.

Create pull requests to integrate reviewed changes. Coordinate shared API contracts, database keys and UI components before implementation. Complete UI planning and numbered use cases before coding. Reference feature IDs in the relevant code.

## Security
This repository is public. Never commit credentials, AWS access keys, tokens, private user data, test passwords or local environment files. Keep submission-only access credentials outside GitHub. Use sample data without personal information.

## Status
Shared integration baseline (proposed for team review):
- [Shared database, identity and integration contract](Documentation/Integration/Shared-Contract.md)
- [67 feature IDs](Documentation/UseCases/FeatureRegistry.md)
- [OpenAPI HTTP contract](Documentation/API/AlpineAlert.openapi.json) — each route reports source-level implementation status.
- [Developer and integration checklist](Documentation/Integration/Developer-Checklist.md)
- [Shared infrastructure](Infrastructure/uca-template.yaml)
- [Shared development catalog](Data/Shared/README.md)

UCA and baseline catalog source exist. Roi and Jenny still need to implement their remaining routes and AWS functions; cloud deployment and browser acceptance are not claimed. The integration proposal must be reviewed before merging into main.
