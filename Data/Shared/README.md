# Shared development catalog

Resorts.json contains two **fictional** resorts used to exercise the catalog/report link. They are not real resort data, coordinates or weather. From the repository root:

    python Infrastructure/scripts/seed_demo_catalog.py --stack alpinealert-dev --region us-east-1

This prints a dry run; no calls to AWS. After the team approves and deploys the shared development stack, specify --apply to insert only missing items. Do not run in production. Roi will supply 3–5 verified actual resort metadata rows and weather ingestion in his own implementation. Do not populate fake conditions in the working system.
