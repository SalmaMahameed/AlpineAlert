"""Seed synthetic resort metadata into an explicitly chosen development stack.

No requests are made unless --apply is supplied; never seeds weather or real users.
"""
import argparse
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--profile")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    sample = Path(__file__).resolve().parents[2] / "Data/Shared/Resorts.json"
    rows = json.loads(sample.read_text(encoding="utf-8"))
    if not args.apply:
        print(f"DRY RUN: {len(rows)} synthetic resort rows for {args.stack} in {args.region}.")
        print("Use --apply only in the team's authorized development account.")
        return
    import boto3
    from botocore.exceptions import ClientError
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    account = session.client("sts").get_caller_identity()["Account"]
    stack = session.client("cloudformation").describe_stacks(StackName=args.stack)["Stacks"][0]
    table_name = next(out["OutputValue"] for out in stack["Outputs"] if out["OutputKey"] == "ResortsTableName")
    print(f"Account {account}; stack {args.stack}; table {table_name}")
    table = session.resource("dynamodb").Table(table_name)
    for row in rows:
        try:
            table.put_item(Item=row, ConditionExpression="attribute_not_exists(resort_id)")
            print("Created", row["resort_id"])
        except ClientError as error:
            if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            print("Skipped existing", row["resort_id"])

if __name__ == "__main__":
    main()
