# AlpineAlert
Smart ski trip planning and alert system built on AWS Serverless Architecture.

## Project structure
- `ClientSide/` — HTML, CSS, JavaScript and images.
- `ServerSide/` — Python Lambda modules and shared utilities (planned).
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
Initial project structure only; no application or cloud resources have been deployed.
