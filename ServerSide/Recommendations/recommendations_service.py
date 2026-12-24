"""
AlpineAlert — Recommendations & Comparison Service
Owner: Roi Gisman
Feature IDs: F-2.2, F-2.5, F-2.11, F-2.12, F-2.14, F-2.15, F-3.8
"""

import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Tuple
import boto3
from boto3.dynamodb.conditions import Key

DEFAULT_WEIGHTS = {"snow": 1.0 / 3.0, "wind": 1.0 / 3.0, "visibility": 1.0 / 3.0}

WIND_TOLERANCE_MAX_KMH = {
    "LOW": 20.0,
    "MODERATE": 35.0,
    "HIGH": 55.0,
}

_dynamodb = boto3.resource("dynamodb")


def _get_resorts_table():
    return _dynamodb.Table(os.environ.get("ALPINE_RESORTS_TABLE", "Resorts"))


def _get_forecasts_table():
    return _dynamodb.Table(os.environ.get("ALPINE_FORECASTS_TABLE", "Forecasts"))


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _date_range_to_utc_bounds(start_date: str, end_date: str) -> Tuple[int, int]:
    """Convert local YYYY-MM-DD start/end dates to inclusive UTC epoch seconds."""
    start_dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
    end_dt = datetime.fromisoformat(end_date).replace(
        hour=23, minute=59, second=59, tzinfo=timezone.utc
    )
    if end_dt < start_dt:
        raise ValueError("end_date cannot be earlier than start_date")
    return int(start_dt.timestamp()), int(end_dt.timestamp())


def _resolve_weights(preferences: Optional[Dict[str, Any]]) -> Dict[str, float]:
    """Use user weights if valid (nonnegative summing to ~1), else equal defaults."""
    raw = (preferences or {}).get("weights")
    if not isinstance(raw, dict):
        return dict(DEFAULT_WEIGHTS)

    keys = ("snow", "wind", "visibility")
    try:
        vals = {k: float(raw[k]) for k in keys}
    except (KeyError, TypeError, ValueError):
        return dict(DEFAULT_WEIGHTS)

    if any(v < 0 for v in vals.values()):
        return dict(DEFAULT_WEIGHTS)

    total = sum(vals.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)

    return {k: v / total for k, v in vals.items()}


def _score_snow(total_fresh_snow_cm: float, preferred_snow: Optional[str]) -> float:
    if preferred_snow == "FRESH_POWDER":
        # Fresh powder lovers reward deeper snowfall (max at 30cm+)
        return max(0.0, min(100.0, (total_fresh_snow_cm / 30.0) * 100.0))
    if preferred_snow == "GROOMED":
        # Groomed preference favors moderate/light fresh snow (0–15cm)
        if total_fresh_snow_cm <= 15.0:
            return 85.0 + (15.0 - total_fresh_snow_cm)
        return max(30.0, 100.0 - (total_fresh_snow_cm - 15.0) * 2.5)
    # Default curve
    return max(0.0, min(100.0, 40.0 + (total_fresh_snow_cm / 25.0) * 60.0))


def _score_wind(avg_wind_kmh: float, wind_tolerance: Optional[str]) -> float:
    max_ok = WIND_TOLERANCE_MAX_KMH.get(wind_tolerance or "MODERATE", 35.0)
    if avg_wind_kmh <= max_ok * 0.4:
        return 100.0
    if avg_wind_kmh >= max_ok * 1.5:
        return 0.0
    ratio = (avg_wind_kmh - max_ok * 0.4) / (max_ok * 1.1)
    return max(0.0, min(100.0, (1.0 - ratio) * 100.0))


def _score_visibility(avg_visibility_m: float) -> float:
    # 5000m+ is clear (100), 200m or below is poor (0)
    if avg_visibility_m >= 5000.0:
        return 100.0
    if avg_visibility_m <= 200.0:
        return 0.0
    return max(0.0, min(100.0, ((avg_visibility_m - 200.0) / 4800.0) * 100.0))


def _default_queue_lookup(resort_id: str) -> Optional[float]:
    """
    Use Salma's shared helper to fetch unexpired, unflagged crowd reports.
    Returns average queue_minutes or None when no valid queue reports exist.
    """
    try:
        from Community.uca_reports import rankable_queue_reports
    except ImportError:
        return None

    reports = rankable_queue_reports(resort_id) or []
    queues = [
        float(r["queue_minutes"])
        for r in reports
        if isinstance(r, dict) and r.get("queue_minutes") is not None
    ]
    if not queues:
        return None
    return round(sum(queues) / len(queues), 1)


def _fetch_slots_in_window(
    forecasts_table, resort_id: str, start_utc: int, end_utc: int
) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    kwargs: Dict[str, Any] = {
        "KeyConditionExpression": Key("resort_id").eq(resort_id)
        & Key("slot_utc").between(start_utc, end_utc),
        "ScanIndexForward": True,
    }
    while True:
        resp = forecasts_table.query(**kwargs)
        items.extend(resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        kwargs["ExclusiveStartKey"] = last_key
    return items


def score_single_resort(
    resort: Dict[str, Any],
    slots: List[Dict[str, Any]],
    ski_level: str,
    preferences: Optional[Dict[str, Any]],
    queue_minutes: Optional[float],
    window_start_utc: int,
    window_end_utc: int,
) -> Dict[str, Any]:
    """Compute a single Recommendation schema object for a resort."""
    resort_id = resort["resort_id"]
    missing_fields: List[str] = []

    if not slots:
        return {
            "resort_id": resort_id,
            "score": None,
            "available": False,
            "reason": "No forecast data available for the selected dates.",
            "window_start_utc": window_start_utc,
            "window_end_utc": window_end_utc,
            "queue_minutes": queue_minutes,
            "missing_fields": ["forecast"],
        }

    snows = [_to_float(s.get("fresh_snow_cm")) for s in slots if s.get("fresh_snow_cm") is not None]
    winds = [_to_float(s.get("wind_kmh")) for s in slots if s.get("wind_kmh") is not None]
    vis_list = [_to_float(s.get("visibility_m")) for s in slots if s.get("visibility_m") is not None]
    fetched_times = [int(s["fetched_at"]) for s in slots if s.get("fetched_at") is not None]
    latest_fetched_at = max(fetched_times) if fetched_times else None

    if not snows:
        missing_fields.append("fresh_snow_cm")
    if not winds:
        missing_fields.append("wind_kmh")
    if not vis_list:
        missing_fields.append("visibility_m")

    # Essential data check: never fabricate a score when all core metrics are absent
    if not snows and not winds and not vis_list:
        return {
            "resort_id": resort_id,
            "score": None,
            "available": False,
            "reason": "Weather metrics are missing for the selected dates.",
            "window_start_utc": window_start_utc,
            "window_end_utc": window_end_utc,
            "fetched_at": latest_fetched_at,
            "queue_minutes": queue_minutes,
            "missing_fields": missing_fields,
        }

    weights = _resolve_weights(preferences)
    prefs = preferences or {}
    component_scores: Dict[str, float] = {}
    active_weight_sum = 0.0
    weighted_total = 0.0
    total_snow_cm: Optional[float] = None

    if snows:
        total_snow_cm = round(sum(snows), 2)
        s_snow = _score_snow(total_snow_cm, prefs.get("preferred_snow"))
        component_scores["snow"] = round(s_snow, 1)
        weighted_total += s_snow * weights["snow"]
        active_weight_sum += weights["snow"]

    if winds:
        avg_wind = sum(winds) / len(winds)
        s_wind = _score_wind(avg_wind, prefs.get("wind_tolerance"))
        component_scores["wind"] = round(s_wind, 1)
        weighted_total += s_wind * weights["wind"]
        active_weight_sum += weights["wind"]

    if vis_list:
        avg_vis = sum(vis_list) / len(vis_list)
        s_vis = _score_visibility(avg_vis)
        component_scores["visibility"] = round(s_vis, 1)
        weighted_total += s_vis * weights["visibility"]
        active_weight_sum += weights["visibility"]

    final_score = weighted_total / active_weight_sum if active_weight_sum > 0 else 0.0

    # Slight penalty if requested ski level is not explicitly listed as supported
    supported = resort.get("supported_levels") or []
    level_note = ""
    if ski_level and supported and ski_level not in supported:
        final_score = max(0.0, final_score - 15.0)
        level_note = f" Level {ski_level} is not marked as supported."

    # Optional light penalty for long reported queues (unflagged community reports)
    queue_note = ""
    if queue_minutes is not None:
        if queue_minutes >= 45:
            final_score = max(0.0, final_score - 10.0)
            queue_note = f" Long reported queue (~{int(queue_minutes)} min)."
        elif queue_minutes >= 20:
            final_score = max(0.0, final_score - 4.0)
            queue_note = f" Moderate reported queue (~{int(queue_minutes)} min)."

    final_score = round(max(0.0, min(100.0, final_score)), 1)

    reason_parts = []
    if total_snow_cm is not None:
        reason_parts.append(f"{total_snow_cm} cm fresh snow forecast")
    if "wind" in component_scores:
        reason_parts.append(f"wind score {component_scores['wind']}/100")
    if "visibility" in component_scores:
        reason_parts.append(f"visibility score {component_scores['visibility']}/100")
    reason = ", ".join(reason_parts).capitalize() + "." + level_note + queue_note
    if missing_fields:
        reason += f" Missing: {', '.join(missing_fields)}."

    result: Dict[str, Any] = {
        "resort_id": resort_id,
        "score": final_score,
        "component_scores": component_scores,
        "reason": reason,
        "available": True,
        "window_start_utc": window_start_utc,
        "window_end_utc": window_end_utc,
        "queue_minutes": queue_minutes,
    }
    if latest_fetched_at is not None:
        result["fetched_at"] = latest_fetched_at
    if total_snow_cm is not None:
        result["fresh_snow_cm"] = total_snow_cm
    if missing_fields:
        result["missing_fields"] = missing_fields
    return result


def compute_recommendations(
    body: Dict[str, Any],
    resorts_table=None,
    forecasts_table=None,
    queue_lookup: Optional[Callable[[str], Optional[float]]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Implements POST /recommendations
    Features: F-2.2, F-2.5, F-2.11, F-2.12, F-2.14, F-2.15, F-3.8
    """
    start_date = body.get("start_date")
    end_date = body.get("end_date")
    if not start_date or not end_date:
        raise ValueError("start_date and end_date are required")

    start_utc, end_utc = _date_range_to_utc_bounds(start_date, end_date)
    requested_ids = body.get("resort_ids")
    ski_level = body.get("ski_level") or "INTERMEDIATE"
    preferences = body.get("preferences") or {}

    r_table = resorts_table or _get_resorts_table()
    f_table = forecasts_table or _get_forecasts_table()
    q_fn = queue_lookup or _default_queue_lookup

    resorts: List[Dict[str, Any]] = []
    if requested_ids:
        for rid in requested_ids:
            item = r_table.get_item(Key={"resort_id": rid}, ConsistentRead=True).get("Item")
            if item and item.get("active") is True:
                resorts.append(item)
    else:
        scan_kwargs: Dict[str, Any] = {}
        while True:
            resp = r_table.scan(**scan_kwargs)
            for item in resp.get("Items", []):
                if item.get("active") is True:
                    resorts.append(item)
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            scan_kwargs["ExclusiveStartKey"] = last_key

    results: List[Dict[str, Any]] = []
    for resort in resorts:
        slots = _fetch_slots_in_window(f_table, resort["resort_id"], start_utc, end_utc)
        queue_min = q_fn(resort["resort_id"])
        rec = score_single_resort(
            resort=resort,
            slots=slots,
            ski_level=ski_level,
            preferences=preferences,
            queue_minutes=queue_min,
            window_start_utc=start_utc,
            window_end_utc=end_utc,
        )
        results.append(rec)

    # Sort: available scored resorts descending, unavailable last
    results.sort(
        key=lambda r: (r["available"] and r["score"] is not None, r["score"] if r["score"] is not None else -1.0),
        reverse=True,
    )
    return {"items": results}