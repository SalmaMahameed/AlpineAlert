"""
AlpineAlert — Resorts & Recommendations HTTP API Lambda Handler
Owner: Roi Gisman
Feature IDs: F-2.1, F-2.2, F-2.3, F-2.5, F-2.7, F-2.10, F-2.11, F-2.12, F-2.14, F-2.15, F-3.8
"""

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import boto3
from boto3.dynamodb.conditions import Key

from Resorts.resorts_service import (
    get_active_resort,
    get_resort_forecast,
    list_active_resorts,
)
from Recommendations.recommendations_service import (
    _fetch_slots_in_window,
    compute_recommendations,
)

_dynamodb = boto3.resource("dynamodb")


def _json_response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _actor_user_id(event: Dict[str, Any]) -> str:
    """
    Extract verified Cognito sub via shared Common/uca_core.py if available.
    Falls back to API Gateway JWT authorizer claims.
    """
    try:
        from Common.uca_core import actor_from

        actor = actor_from(event)
        return actor["user_id"]
    except ImportError:
        claims = (
            event.get("requestContext", {})
            .get("authorizer", {})
            .get("jwt", {})
            .get("claims", {})
        )
        sub = claims.get("sub")
        if not sub:
            raise PermissionError("Missing authenticated user")
        return sub


def _build_dashboard(
    user_id: str,
    resorts_table=None,
    forecasts_table=None,
    targets_table=None,
    trip_members_table=None,
    notifications_table=None,
) -> Dict[str, Any]:
    """
    Implements GET /dashboard
    Features: F-2.1, F-2.2, F-2.3
    Returns:
      favorite_count, upcoming_trip_count, unread_notification_count,
      recommendations, weather_warning, forecast_days (4 days)
    """
    r_tbl = resorts_table or _dynamodb.Table(os.environ.get("ALPINE_RESORTS_TABLE", "Resorts"))
    f_tbl = forecasts_table or _dynamodb.Table(os.environ.get("ALPINE_FORECASTS_TABLE", "Forecasts"))
    t_tbl = targets_table or _dynamodb.Table(os.environ.get("ALPINE_ALERT_TARGETS_TABLE", "AlertTargets"))
    tm_tbl = trip_members_table or _dynamodb.Table(os.environ.get("ALPINE_TRIP_MEMBERS_TABLE", "TripMembers"))
    n_tbl = notifications_table or _dynamodb.Table(os.environ.get("ALPINE_NOTIFICATIONS_TABLE", "Notifications"))

    # 1. Favorites count (AlertTargets.ByTargetUser where watch_enabled == True)
    fav_ids: List[str] = []
    try:
        resp = t_tbl.query(
            IndexName="ByTargetUser",
            KeyConditionExpression=Key("user_id").eq(user_id),
        )
        fav_ids = [
            item["resort_id"]
            for item in resp.get("Items", [])
            if item.get("watch_enabled") is True
        ]
    except Exception:
        fav_ids = []

    # 2. Upcoming trips count (TripMembers.ByUser where member_status in ACTIVE/INVITED)
    trip_count = 0
    try:
        resp = tm_tbl.query(
            IndexName="ByUser",
            KeyConditionExpression=Key("user_id").eq(user_id),
        )
        trip_count = sum(
            1
            for item in resp.get("Items", [])
            if item.get("member_status") in ("ACTIVE", "INVITED")
        )
    except Exception:
        trip_count = 0

    # 3. Unread notifications count
    unread_count = 0
    try:
        resp = n_tbl.query(
            KeyConditionExpression=Key("user_id").eq(user_id),
        )
        unread_count = sum(
            1 for item in resp.get("Items", []) if item.get("read_at") is None
        )
    except Exception:
        unread_count = 0

    # 4. Recommendations for next 4 days (starting today UTC)
    today = datetime.now(timezone.utc).date()
    end_date = today + timedelta(days=3)
    rec_result = compute_recommendations(
        body={
            "start_date": today.isoformat(),
            "end_date": end_date.isoformat(),
            "trip_type": "PERSONAL",
            "resort_ids": fav_ids if fav_ids else None,
        },
        resorts_table=r_tbl,
        forecasts_table=f_tbl,
    )
    recommendations = rec_result.get("items", [])[:5]

    # 5. 4-day snow forecast chart & weather warning (based on top favorite or top recommended resort)
    primary_resort_id = (
        fav_ids[0]
        if fav_ids
        else (recommendations[0]["resort_id"] if recommendations else None)
    )
    forecast_days: List[Dict[str, Any]] = []
    weather_warning: Optional[str] = None

    for offset in range(4):
        day_date = today + timedelta(days=offset)
        day_str = day_date.isoformat()
        if not primary_resort_id:
            forecast_days.append({"date": day_str, "fresh_snow_cm": None})
            continue

        day_start = int(datetime(day_date.year, day_date.month, day_date.day, tzinfo=timezone.utc).timestamp())
        day_end = day_start + 86399
        slots = _fetch_slots_in_window(f_tbl, primary_resort_id, day_start, day_end)

        snow_vals = [float(s["fresh_snow_cm"]) for s in slots if s.get("fresh_snow_cm") is not None]
        wind_vals = [float(s["wind_kmh"]) for s in slots if s.get("wind_kmh") is not None]

        forecast_days.append(
            {
                "date": day_str,
                "fresh_snow_cm": round(sum(snow_vals), 1) if snow_vals else None,
            }
        )

        if weather_warning is None and wind_vals and max(wind_vals) >= 45.0:
            weather_warning = f"Strong winds ({int(max(wind_vals))} km/h) expected at {primary_resort_id} on {day_str}."

    return {
        "favorite_count": len(fav_ids),
        "upcoming_trip_count": trip_count,
        "unread_notification_count": unread_count,
        "recommendations": recommendations,
        "weather_warning": weather_warning,
        "forecast_days": forecast_days,
    }


def _parse_int_param(raw: Optional[str], name: str) -> Optional[int]:
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer")


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    http = event.get("requestContext", {}).get("http", {})
    method = http.get("method", "").upper()
    path = event.get("rawPath", "")
    path_params = event.get("pathParameters") or {}
    query_params = event.get("queryStringParameters") or {}

    try:
        # Enforce authenticated actor on all protected routes
        user_id = _actor_user_id(event)

        if method == "GET" and path == "/resorts":
            return _json_response(200, list_active_resorts())

        if method == "GET" and path.startswith("/resorts/") and path.endswith("/forecast"):
            resort_id = path_params.get("resort_id") or path.split("/")[2]
            from_utc = _parse_int_param(query_params.get("from_utc"), "from_utc")
            to_utc = _parse_int_param(query_params.get("to_utc"), "to_utc")
            data = get_resort_forecast(resort_id, from_utc=from_utc, to_utc=to_utc)
            return _json_response(200, data)

        if method == "GET" and path.startswith("/resorts/"):
            resort_id = path_params.get("resort_id") or path.split("/")[2]
            resort = get_active_resort(resort_id)
            if resort is None:
                return _json_response(404, {"message": "Resort not found"})
            return _json_response(200, resort)

        if method == "POST" and path == "/recommendations":
            body = json.loads(event.get("body") or "{}")
            data = compute_recommendations(body)
            return _json_response(200, data)

        if method == "GET" and path == "/dashboard":
            data = _build_dashboard(user_id)
            return _json_response(200, data)

        return _json_response(404, {"message": "Route not found"})

    except PermissionError as exc:
        return _json_response(403, {"message": str(exc)})
    except LookupError as exc:
        return _json_response(404, {"message": str(exc)})
    except (ValueError, json.JSONDecodeError) as exc:
        return _json_response(400, {"message": str(exc)})
    except Exception:
        return _json_response(500, {"message": "Internal server error"})