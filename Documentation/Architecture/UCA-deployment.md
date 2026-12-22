# Deploy and test Users, Community & Admin

## Before deploying
- Confirm with the team and lecturer that Cognito, API Gateway HTTP API and AWS SAM are permitted. AWS Academy/Learner Lab may restrict Cognito, CloudFormation, IAM role creation, and other services. This template has not been deployed; do not treat an AccessDenied as a code bug without checking lab permissions.
- Use an authorized AWS development account and region. Resources may incur charges. Do not commit AWS access keys, passwords, or real test data to this public repo.
- Install AWS CLI and SAM CLI. Configure authorized credentials locally via the lab/account instructions.

## Deploy from repository root

```powershell
aws sts get-caller-identity
sam validate --lint --template-file Infrastructure/uca-template.yaml
sam build --template-file Infrastructure/uca-template.yaml
sam deploy --guided --stack-name alpinealert-dev --region us-east-1 --capabilities CAPABILITY_IAM
```

During guided deployment allow IAM role creation only if authorized. Keep the local origin parameter at its default for port 5500, or provide your exact Live Server origin. For a shared deployment, add the team's HTTPS origin. Do not set broad wildcard production CORS.

Copy the public stack outputs Region, UserPoolId, ClientId and ApiBaseUrl into ClientSide/JS/uca-config.js locally. These are public identifiers, not credentials. No client secret is needed. Use the single shared config and UserPool. The integration baseline provisions all shared tables. See Documentation/Integration/Developer-Checklist.md. Before creating a report, load development catalog data using Data/Shared/README.md.

Open ClientSide/HTML/home.html using Live Server. Register an account with an email you control and confirm it. For an administrator, create and verify a separate test account, then in the Cognito console select the pool → Users → account → add to group admins. Sign out and back in. Regular users must not be able to add themselves to the admin group.

## Test
Run the checks in PowerShell from the repository root. Package and browser installation needs network access once. The tests themselves run locally with synthetic data.

```powershell
python -m pip install boto3 PyYAML playwright
python -m playwright install chromium
python -m unittest discover -s Tests/UnitTests -p "test_*.py" -v
python -m unittest discover -s Tests/IntegrationTests -p "test_uca_browser.py" -v
Get-ChildItem ClientSide/JS/uca-*.js | ForEach-Object { node --check $_.FullName }
```

The browser suite runs the real HTML, CSS and JavaScript in Chromium. Playwright intercepts all requests inside each isolated test context. Fixtures from Data/UCA and Data/Shared are copied into memory with current dates and test statuses. The suite supplies test authentication, catalog, moderation and photo upload responses. It never changes the data files or the checked-in configuration. If using a locally installed Chromium binary, set the CHROMIUM_EXECUTABLE environment variable to its full path.

Live Server can open Home, Login and Register before deployment. The normal app requires a verified session to display community and admin content. See [UCA checks](uca-integration-checklist.md) for the local results and the separate cloud acceptance checklist.

## Scope and known limitations
- No live AWS resources are created by committing the source. A deployed environment still needs end-to-end verification.
- The development template provisions the shared catalog and 13 tables, but does not yet deploy the shared website, CloudFront or the remaining Roi/Jenny functions. Login routes to Community for regular users until Dashboard is ready.
- For the small student prototype, list APIs scan all records. No refresh-token flow, image malware/content scanning, production monitoring, automated retention for DynamoDB data, or full security hardening is implemented. User-provided image content is limited by declared MIME type and size, not decoded or scanned.
- Application blocking is checked by this module on every authenticated API request; other modules must use the same policy. Already-running requests and signed photo URLs can remain valid briefly.
- The default S3 photo lifecycle is 30 days. Admin history may contain expired photo links.
- Repeat the visual review when the shared dashboard and resort pages are available. See the design notes in the UCA checklist.
- On cleanup, empty the development photo bucket if necessary and use sam delete for the development stack only, after confirming no teammates depend on it.
