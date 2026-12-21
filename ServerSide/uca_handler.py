"""HTTP API Lambda entry point for the Users, Community and Admin module."""
import logging
from Common.uca_core import ApiError, actor_from, body_of, require_admin, response
from Users.uca_users import list_users, set_user_status
from Community.uca_reports import (
    change_report, create_report, get_report, interact, list_reports, present, upload_request, visible,
)
from Admin.uca_admin import moderate, stats
from Resorts.shared_catalog import list_catalog, get_resort

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    try:
        route = event.get("routeKey", "")
        actor = actor_from(event)
        params = event.get("pathParameters") or {}
        report_id = params.get("report_id")
        if route.startswith(("GET /admin/", "POST /admin/", "PATCH /admin/", "DELETE /admin/")):
            require_admin(actor)
        if route == "GET /users/me":
            return response(200, actor)
        if route == "GET /resorts":
            return response(200, {"items": list_catalog()})
        if route == "GET /resorts/{resort_id}":
            return response(200, get_resort(params.get("resort_id")))
        if route == "GET /reports":
            query = event.get("queryStringParameters") or {}
            return response(200, {"items": list_reports(resort_id=query.get("resort_id"))})
        if route == "POST /reports":
            return response(201, create_report(actor, body_of(event)))
        if route == "POST /reports/upload":
            return response(200, upload_request(actor, body_of(event)))
        if route == "GET /reports/{report_id}":
            item = get_report(report_id)
            if not visible(item):
                raise ApiError(404, "Report not found.")
            return response(200, present(item))
        if route == "PATCH /reports/{report_id}":
            return response(200, change_report(actor, report_id, body_of(event)))
        if route == "DELETE /reports/{report_id}":
            return response(200, change_report(actor, report_id))
        if route == "POST /reports/{report_id}/vote":
            return response(200, interact(actor, report_id, "vote", body_of(event)))
        if route == "POST /reports/{report_id}/flag":
            return response(200, interact(actor, report_id, "flag", body_of(event)))
        if route == "GET /admin/stats":
            return response(200, stats())
        if route == "GET /admin/reports":
            return response(200, {"items": list_reports(admin=True)})
        if route == "PATCH /admin/reports/{report_id}":
            return response(200, moderate(report_id, body_of(event)))
        if route == "GET /admin/users":
            return response(200, {"items": list_users()})
        if route == "PATCH /admin/users/{user_id}":
            return response(200, set_user_status(actor, params.get("user_id"), body_of(event)))
        raise ApiError(404, "Route not found.")
    except ApiError as error:
        return response(error.status, {"message": str(error)})
    except Exception:
        # Avoid logging event bodies, tokens or user-provided personal data.
        logger.error("UCA request failed; request ID: %s", getattr(context, "aws_request_id", "unknown"))
        return response(500, {"message": "An internal error occurred."})
