"""Shared helpers for the Users, Community and Admin module."""
import json
import os
import time
from decimal import Decimal

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError
from botocore.config import Config

dynamodb = boto3.resource("dynamodb")
db_client = boto3.client("dynamodb")
cognito = boto3.client("cognito-idp")
s3 = boto3.client("s3", config=Config(signature_version="s3v4"))
users = dynamodb.Table(os.environ["UCA_USERS_TABLE"])
reports = dynamodb.Table(os.environ["UCA_REPORTS_TABLE"])
resorts = dynamodb.Table(os.environ["ALPINE_RESORTS_TABLE"])
interactions = dynamodb.Table(os.environ["UCA_INTERACTIONS_TABLE"])
bucket = os.environ["UCA_PHOTOS_BUCKET"]
pool_id = os.environ["UCA_POOL_ID"]
client_id = os.environ["UCA_CLIENT_ID"]
serializer = TypeSerializer()


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def now():
    return int(time.time())


def response(status, data):
    def encode(value):
        if isinstance(value, Decimal):
            return int(value) if value == value.to_integral_value() else float(value)
        raise TypeError("Unsupported response value")
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(data, default=encode),
    }


def body_of(event):
    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            import base64
            raw = base64.b64decode(raw).decode("utf-8")
        body = json.loads(raw)
        if not isinstance(body, dict):
            raise ValueError()
        return body
    except (ValueError, UnicodeError, TypeError):
        raise ApiError(400, "Invalid JSON request.")


def required_text(body, field, maximum):
    value = body.get(field)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise ApiError(400, f"{field} is required (max {maximum} characters).")
    return value.strip()


def scan_all(table, **kwargs):
    items = []
    while True:
        result = table.scan(**kwargs)
        items.extend(result.get("Items", []))
        if "LastEvaluatedKey" not in result:
            return items
        kwargs["ExclusiveStartKey"] = result["LastEvaluatedKey"]


def group_names(value):
    # API Gateway HTTP API JWT claims may contain a string such as "[admins]".
    if isinstance(value, list):
        return {str(v) for v in value}
    if not isinstance(value, str):
        return set()
    return {v.strip().strip('"').strip("'") for v in value.strip("[]").split(",") if v.strip()}


# F-1.4, F-1.7 — shared authentication and account blocking for every module.
def actor_from(event):
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    if not claims.get("sub") or claims.get("token_use") != "id" or claims.get("aud") != client_id:
        raise ApiError(401, "A valid ID token is required.")
    user_id = claims["sub"]
    role = "admin" if "admins" in group_names(claims.get("cognito:groups")) else "user"
    existing = users.get_item(Key={"user_id": user_id}, ConsistentRead=True).get("Item", {})
    if existing.get("status", "active") != "active":
        raise ApiError(403, "Your access to AlpineAlert has been blocked.")
    # Preserve status, including a concurrent administrator block.
    try:
        result = users.update_item(
            Key={"user_id": user_id},
            UpdateExpression="SET #n = if_not_exists(#n, :name), email = :email, #r = :role, #s = if_not_exists(#s, :active), created_at = if_not_exists(created_at, :now)",
            ConditionExpression="attribute_not_exists(#s) OR #s = :active",
            ExpressionAttributeNames={"#n": "name", "#r": "role", "#s": "status"},
            ExpressionAttributeValues={":name": claims.get("name", "Skier"), ":email": claims.get("email", ""), ":role": role,
                                       ":active": "active", ":now": now()},
            ReturnValues="ALL_NEW",
        )
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ApiError(403, "Your access to AlpineAlert has been blocked.")
        raise
    return result["Attributes"]


# F-1.7 — current administrator authorization.
def require_admin(actor):
    if actor["role"] != "admin":
        raise ApiError(403, "Administrator access is required.")
    # Check current group membership too, so a previously issued token does
    # not retain administrator rights after the account leaves the group.
    paginator = cognito.get_paginator("list_users_in_group")
    for page in paginator.paginate(UserPoolId=pool_id, GroupName="admins"):
        for account in page.get("Users", []):
            if any(a["Name"] == "sub" and a["Value"] == actor["user_id"] for a in account.get("Attributes", [])):
                return
    raise ApiError(403, "Administrator access is required.")


def typed(mapping):
    return {key: serializer.serialize(value) for key, value in mapping.items()}
