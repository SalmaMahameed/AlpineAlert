# Integration workflow — team review and acceptance

## Review and merge (before development)
1. Salma, Roi and Jenny review shared contract, registry, TableKeys.json and the OpenAPI file. Resolve concerns in the integration PR. This branch includes Salma's existing UCA implementation; do not independently merge the same code again.
2. After approval merge the integration PR into main, then synchronize each feature branch via merge main (not force-push or reset). Example in VS Code terminal (repeat for your own branch):
   ```bash
   git fetch origin
   git switch feature/resorts-recommendations
   git merge origin/main
   git push origin feature/resorts-recommendations
   ```
   If there are conflicts, resolve them with the relevant owner and run tests before pushing. Never overwrite teammates' uncommitted work.
3. Use the common infrastructure template. The existing AWS::Serverless::HttpApi logical ID UcaApi stays stable to avoid replacing the API. New functions attach events to UcaApi and use the same JWT authorizer. Do not add duplicate route keys. Table names are resolved with Ref; use the Outputs when working locally. All owners add own API routes, least-privilege IAM policies and feature comments to their code. Update API operation x-implementation-status only after code exists and separately record cloud verification.
4. Replace the temporary login route only when dashboard.html exists. Verify all Figma screens, links and responsive behavior; each person owns their module. Keep the third AWS account clean until repeatable installation is tested.

## Local validation
Install boto3, PyYAML (used by contract tests), and optionally openapi-spec-validator:

```bash
python -m pip install boto3 PyYAML
python -m unittest discover -s Tests/UnitTests -p "test_*.py" -v
```
Check each JS with node --check. This does not replace browser/runtime tests or SAM validation.

## Shared development deployment (authorized account only)
```bash
aws sts get-caller-identity
sam validate --lint --template-file Infrastructure/uca-template.yaml
sam build --template-file Infrastructure/uca-template.yaml
sam deploy --guided --stack-name alpinealert-dev --region us-east-1 --capabilities CAPABILITY_IAM
```
Use the exact allowed Live Server and deployed HTTPS origins; keep secrets out of the public repository. SAM/CloudFormation and required services must be available in your AWS Academy account. If IAM role creation is restricted, consult the lecturer for approved existing roles. Copy the four public outputs to a local uca-config.js. Do not persist AWS credentials or real passwords in Git. Seed synthetic catalog rows only in dev using Data/Shared/README.md, then replace with verified catalog data for final demo.

## Integration acceptance cases (pending live execution)
| ID | Owners | Scenario and expected result |
|---|---|---|
| INT-01 | Salma + all | Register/verify/login; all protected pages reuse same token and /users/me; sign out clears same token. |
| INT-02 | Salma + all | Block test user from admin; all protected endpoints return 403 on subsequent requests, including valid previously-issued ID token. Unblock restores user access. User cannot call admin or edit roles. |
| INT-03 | Salma + Roi | Seed catalog; form selects canonical resort_id; invalid/nonexistent ID is rejected. |
| INT-04 | Salma + Roi | Post crowd report with queue_minutes=12, query /reports?resort_id; recommendations use eligible queue measurements, not other resort's reports. Unknown/expired/removed/flagged reports excluded from ranking. |
| INT-05 | Salma + Jenny | Edit profile name/preferences; repeat /users/me; edited values persist and blocked-user decision unchanged. |
| INT-06 | Roi + Jenny | Favorite from Resort Details; same item appears in Favorites and Alert Settings; deletion turns off watch but preserves valid presence. |
| INT-07 | Jenny + Roi | Check in site A then site B; only B is current. Expiry no longer counts, no duplicate presence. |
| INT-08 | Roi + Jenny | Recommendation opens Trip Planner with resort_id and date inputs; create DRAFT plus OWNER membership; saved trip visible in dashboard. |
| INT-09 | Jenny | Invite friend; invitee cannot see full plan until accepting, only active members vote/propose. Duplicate invite, stale version, foreign trip access rejected. |
| INT-10 | Roi + Jenny | Update semantic forecast; stream routes one versioned event, SQS processes affected trip and creates proposal; unchanged value does not trigger new alert. |
| INT-11 | Jenny | Repeated delivery does not duplicate in-app notification; email only opt-in confirmed subscription; forced processing errors reach DLQ. Owner accepts/rejects; no automatic plan change. |
| INT-12 | All | Desktop/mobile navigation; valid states, loading/errors, empty list, no unavailable page links; user/admin separation. |
| INT-13 | All | No real credentials/private data in repo. Final install on reserved clean account using scripts and instructions, include deployment output and test evidence. |

Record tester, date, account/region (not credentials), expected result, observed result, and pass/fail for every acceptance case. Do not mark any cloud case passed until actually tested.
