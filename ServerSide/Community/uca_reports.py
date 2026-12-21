"""Community reports, private image upload, voting and flags."""
from uuid import uuid4

from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key
from Resorts.shared_catalog import get_resort, validate_resort_id

from Common.uca_core import (
    ApiError, bucket, db_client, interactions, now, reports, required_text,
    s3, scan_all, typed,
)

CATEGORIES = {"snow", "crowd", "slope", "hazard", "other"}
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024
REPORT_LIFETIME = 72 * 60 * 60


# F-1.11
def upload_request(actor, body):
    mime = body.get("content_type")
    if not isinstance(mime, str) or mime not in IMAGE_TYPES:
        raise ApiError(400, "Use JPEG, PNG or WebP.")
    key = f'reports/{actor["user_id"]}/{uuid4().hex}{IMAGE_TYPES[mime]}'
    post = s3.generate_presigned_post(
        Bucket=bucket, Key=key, Fields={"Content-Type": mime},
        Conditions=[{"Content-Type": mime}, ["content-length-range", 1, MAX_IMAGE_SIZE]],
        ExpiresIn=300,
    )
    return {**post, "key": key}


def verified_photo(actor, key):
    prefix = f'reports/{actor["user_id"]}/'
    if not isinstance(key, str) or not key.startswith(prefix):
        raise ApiError(400, "Invalid photo key.")
    filename = key[len(prefix):]
    if "/" in filename or not filename.endswith(tuple(IMAGE_TYPES.values())):
        raise ApiError(400, "Invalid photo key.")
    try:
        metadata = s3.head_object(Bucket=bucket, Key=key)
    except ClientError:
        raise ApiError(400, "Upload the image before publishing.")
    if metadata.get("ContentType") not in IMAGE_TYPES or not 0 < metadata.get("ContentLength", 0) <= MAX_IMAGE_SIZE:
        raise ApiError(400, "Unsupported image size or type.")
    return key


def fields(actor, body):
    category = required_text(body, "category", 20)
    if category not in CATEGORIES:
        raise ApiError(400, "Unknown report category.")
    resort_id = validate_resort_id(body.get("resort_id"))
    resort = get_resort(resort_id)
    result = {
        "resort_id": resort_id,
        "resort_name": resort["name"],
        "category": category,
        "title": required_text(body, "title", 120),
        "description": required_text(body, "description", 2000),
    }
    queue = body.get("queue_minutes")
    if queue is not None:
        if category != "crowd" or type(queue) is not int or not 0 <= queue <= 600:
            raise ApiError(400, "queue_minutes must be an integer 0–600 for crowd reports.")
        result["queue_minutes"] = queue
    if "photo_key" in body:
        result["photo_key"] = verified_photo(actor, body["photo_key"])
    return result


# F-1.17
def visible(item):
    return item.get("status") == "published" and item.get("expires_at", 0) > now()


def get_report(report_id):
    item = reports.get_item(Key={"report_id": report_id}, ConsistentRead=True).get("Item")
    if not item:
        raise ApiError(404, "Report not found.")
    return item


def present(item, admin=False):
    result = dict(item)
    key = result.pop("photo_key", None)
    if key:
        result["photo_url"] = s3.generate_presigned_url(
            "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=300
        )
    result["expired"] = item["expires_at"] <= now()
    if not admin:
        result.pop("flags", None)
    return result


def query_resort_reports(resort_id):
    validate_resort_id(resort_id)
    args = {"IndexName": "ByResort", "KeyConditionExpression": Key("resort_id").eq(resort_id),
            "ScanIndexForward": False}
    items = []
    while True:
        page = reports.query(**args)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return items
        args["ExclusiveStartKey"] = page["LastEvaluatedKey"]


# F-1.8, F-1.9, F-1.23 — indexed resort read for the recommendations module.
def list_reports(admin=False, resort_id=None):
    if resort_id is None:
        items = scan_all(reports)
    else:
        # GSI may lag recent moderation/edit; recheck base records.
        items = []
        for candidate in query_resort_reports(resort_id):
            item = reports.get_item(Key={"report_id": candidate["report_id"]},
                                    ConsistentRead=True).get("Item")
            if item and item.get("resort_id") == resort_id:
                items.append(item)
    if not admin:
        items = [item for item in items if visible(item)]
    return [present(item, admin) for item in sorted(items, key=lambda i: i["created_at"], reverse=True)]


# F-2.11, F-2.15 — server-side queue input. Do not use the public list to rank
# flagged reports; read current base rows because the GSI can be behind.
def rankable_queue_reports(resort_id):
    result = []
    for candidate in query_resort_reports(resort_id):
        item = reports.get_item(Key={"report_id": candidate["report_id"]},
                                ConsistentRead=True).get("Item")
        if (item and item.get("resort_id") == resort_id and visible(item)
                and item.get("category") == "crowd" and item.get("flags", 0) == 0
                and "queue_minutes" in item
                and 0 <= item["queue_minutes"] <= 600):
            result.append({"report_id": item["report_id"], "created_at": item["created_at"],
                           "queue_minutes": item["queue_minutes"]})
    return result


# F-1.10
def create_report(actor, body):
    timestamp = now()
    item = {
        **fields(actor, body), "report_id": uuid4().hex,
        "author_id": actor["user_id"], "author_name": actor["name"],
        "created_at": timestamp, "updated_at": timestamp,
        "expires_at": timestamp + REPORT_LIFETIME,
        "status": "published", "up_votes": 0, "down_votes": 0, "flags": 0,
    }
    reports.put_item(Item=item, ConditionExpression="attribute_not_exists(report_id)")
    return present(item)


# F-1.15, F-1.16
def change_report(actor, report_id, body=None):
    item = get_report(report_id)
    if item["author_id"] != actor["user_id"]:
        raise ApiError(403, "Only the author may change this report.")
    if not visible(item):
        raise ApiError(409, "This report is no longer active.")
    if body is None:
        changes = {"status": "deleted", "updated_at": now()}
    else:
        changes = {**fields(actor, body), "updated_at": now()}
    names = {f"#f{i}": key for i, key in enumerate(changes)}
    values = {f":v{i}": value for i, value in enumerate(changes.values())}
    expression = "SET " + ", ".join(f"#f{i} = :v{i}" for i in range(len(changes)))
    if body is not None and "queue_minutes" not in changes:
        names["#q"] = "queue_minutes"
        expression += " REMOVE #q"
    names["#s"] = "status"
    values.update({":owner": actor["user_id"], ":published": "published", ":now": now()})
    try:
        result = reports.update_item(
            Key={"report_id": report_id},
            UpdateExpression=expression,
            ConditionExpression="author_id = :owner AND #s = :published AND expires_at > :now",
            ExpressionAttributeNames=names, ExpressionAttributeValues=values,
            ReturnValues="ALL_NEW",
        )
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ApiError(409, "Report changed. Refresh the page.")
        raise
    return present(result["Attributes"])


# F-1.12, F-1.14
def interact(actor, report_id, kind, body):
    item = get_report(report_id)
    if not visible(item):
        raise ApiError(409, "This report is no longer active.")
    if item["author_id"] == actor["user_id"]:
        raise ApiError(400, "You cannot vote on or flag your own report.")
    if kind == "vote":
        vote = body.get("vote")
        if vote not in ("up", "down"):
            raise ApiError(400, "Vote must be up or down.")
        counter = "up_votes" if vote == "up" else "down_votes"
        value = vote
    else:
        counter = "flags"
        value = "flag"
    # One immutable vote and one flag per user per report. The transaction
    # prevents duplicate interactions and counter races.
    timestamp = now()
    try:
        db_client.transact_write_items(TransactItems=[
            {"Put": {
                "TableName": interactions.name,
                "Item": typed({"report_id": report_id, "actor_key": kind + "#" + actor["user_id"],
                               "value": value, "created_at": timestamp}),
                "ConditionExpression": "attribute_not_exists(report_id)",
            }},
            {"Update": {
                "TableName": reports.name, "Key": typed({"report_id": report_id}),
                "UpdateExpression": "ADD #counter :one",
                "ConditionExpression": "#s = :published AND expires_at > :now AND author_id <> :actor",
                "ExpressionAttributeNames": {"#counter": counter, "#s": "status"},
                "ExpressionAttributeValues": typed({":one": 1, ":published": "published", ":now": timestamp,
                                                   ":actor": actor["user_id"]}),
            }},
        ])
    except ClientError as error:
        if error.response["Error"]["Code"] == "TransactionCanceledException":
            raise ApiError(409, "You already submitted this action or the report is no longer active.")
        raise
    return {"message": "Action recorded."}
