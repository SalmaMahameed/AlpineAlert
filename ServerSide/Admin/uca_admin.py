"""Administrative report moderation and dashboard statistics."""
from botocore.exceptions import ClientError
from Common.uca_core import ApiError, now, reports, scan_all
from Community.uca_reports import get_report, present
from Users.uca_users import list_users


# F-1.18
def stats():
    accounts = list_users()
    items = scan_all(reports)
    timestamp = now()
    return {
        "users": len(accounts),
        "blocked": sum(u["status"] == "blocked" for u in accounts),
        "published": sum(r["status"] == "published" and r["expires_at"] > timestamp for r in items),
        "flagged": sum(r.get("flags", 0) > 0 for r in items),
        "expired": sum(r["status"] == "published" and r["expires_at"] <= timestamp for r in items),
        "removed": sum(r["status"] == "removed" for r in items),
    }


# F-1.24, F-1.25
def moderate(report_id, body):
    item = get_report(report_id)
    action = body.get("action")
    if action == "remove":
        if item["status"] != "published":
            raise ApiError(409, "Only published reports may be removed.")
        expression = "SET #s = :removed, flags = :zero, updated_at = :now"
        names = {"#s": "status"}
        values = {":removed": "removed", ":zero": 0, ":now": now(), ":published": "published"}
        condition = "#s = :published"
    elif action == "dismiss_flags":
        expression = "SET flags = :zero, updated_at = :now"
        names = {}
        values = {":zero": 0, ":now": now()}
        condition = "attribute_exists(report_id)"
    else:
        raise ApiError(400, "Unsupported moderation action.")
    try:
        result = reports.update_item(
            Key={"report_id": report_id}, UpdateExpression=expression,
            ConditionExpression=condition,
            **({"ExpressionAttributeNames": names} if names else {}),
            ExpressionAttributeValues=values, ReturnValues="ALL_NEW",
        )
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ApiError(409, "Report changed. Refresh the page.")
        raise
    return present(result["Attributes"], admin=True)
