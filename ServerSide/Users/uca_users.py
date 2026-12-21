"""User directory and application-level access management."""
from Common.uca_core import ApiError, cognito, pool_id, scan_all, users


def cognito_admin_ids():
    result = set()
    paginator = cognito.get_paginator("list_users_in_group")
    for page in paginator.paginate(UserPoolId=pool_id, GroupName="admins"):
        for account in page.get("Users", []):
            attrs = {a["Name"]: a["Value"] for a in account.get("Attributes", [])}
            if attrs.get("sub"):
                result.add(attrs["sub"])
    return result


# F-1.19, F-1.20 — administrator user directory.
def list_users():
    profiles = {u["user_id"]: u for u in scan_all(users)}
    admins = cognito_admin_ids()
    result = []
    paginator = cognito.get_paginator("list_users")
    for page in paginator.paginate(UserPoolId=pool_id):
        for account in page.get("Users", []):
            attrs = {a["Name"]: a["Value"] for a in account.get("Attributes", [])}
            user_id = attrs.get("sub")
            if not user_id:
                continue
            status = profiles.get(user_id, {}).get("status", "active")
            result.append({
                "user_id": user_id, "name": profiles.get(user_id, {}).get("name", attrs.get("name", "")),
                "email": attrs.get("email", ""), "role": "admin" if user_id in admins else "user",
                "status": status, "confirmed": account.get("UserStatus") == "CONFIRMED",
            })
    return sorted(result, key=lambda item: item["email"].lower())


# F-1.21, F-1.22 — change application access.
def set_user_status(actor, target_id, body):
    status = body.get("status")
    if status not in ("active", "blocked"):
        raise ApiError(400, "Status must be active or blocked.")
    if target_id == actor["user_id"] or target_id in cognito_admin_ids():
        raise ApiError(403, "Administrator accounts cannot be changed here.")
    # Lookup by immutable Cognito sub, not the email entered by a caller.
    if not any(u["user_id"] == target_id for u in list_users()):
        raise ApiError(404, "User not found.")
    users.update_item(
        Key={"user_id": target_id}, UpdateExpression="SET #s = :status",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":status": status},
    )
    return {"user_id": target_id, "status": status}
