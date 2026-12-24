"""
AlpineAlert — Open-Meteo Forecast Fetcher
Owner: Roi Gisman
Feature IDs: F-2.3, F-2.7, F-2.10, F-3.24
"""

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
import boto3

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
SOURCE_NAME = "open-meteo"
SEMANTIC_FIELDS = ("kind", "temp_c", "fresh_snow_cm", "wind_kmh", "visibility_m")

_dynamodb = boto3.resource("dynamodb")


def _get_resorts_table():
    return _dynamodb.Table(os.environ.get("ALPINE_RESORTS_TABLE", "Resorts"))


def _get_forecasts_table():
    return _dynamodb.Table(os.environ.get("ALPINE_FORECASTS_TABLE", "Forecasts"))


def _to_decimal(value: Any) -> Optional[Decimal]:
    """Convert numeric weather values to DynamoDB-safe Decimal, preserving None."""
    if value is None:
        return None
    return Decimal(str(round(float(value), 2)))


def _iso_hour_to_utc_epoch(iso_str: str) -> int:
    """Convert ISO-8601 UTC timestamp (e.g. '2026-12-24T12:00') to Unix seconds."""
    dt = datetime.fromisoformat(iso_str).replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def fetch_open_meteo_hourly(
    latitude: float,
    longitude: float,
    forecast_days: int = 7,
    timeout_sec: int = 10,
) -> Dict[str, Any]:
    """Fetch hourly forecast JSON from Open-Meteo for a resort coordinate."""
    params = urllib.parse.urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": "temperature_2m,snowfall,wind_speed_10m,visibility",
            "wind_speed_unit": "kmh",
            "timezone": "UTC",
            "forecast_days": forecast_days,
        }
    )
    url = f"{OPEN_METEO_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlpineAlert/1.0"})
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_open_meteo_slots(
    resort_id: str,
    payload: Dict[str, Any],
    fetched_at: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Convert raw Open-Meteo hourly arrays into normalized Forecasts table items.
    Note: absent metrics are omitted rather than fabricated as 0.
    """
    now_ts = int(fetched_at if fetched_at is not None else time.time())
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    snows = hourly.get("snowfall") or []
    winds = hourly.get("wind_speed_10m") or []
    visibilities = hourly.get("visibility") or []

    slots: List[Dict[str, Any]] = []
    for i, t_str in enumerate(times):
        slot_utc = _iso_hour_to_utc_epoch(t_str)
        item: Dict[str, Any] = {
            "resort_id": resort_id,
            "slot_utc": slot_utc,
            "fetched_at": now_ts,
            "source": SOURCE_NAME,
            "kind": "FORECAST",
        }

        temp = temps[i] if i < len(temps) else None
        snow = snows[i] if i < len(snows) else None
        wind = winds[i] if i < len(winds) else None
        vis = visibilities[i] if i < len(visibilities) else None

        if temp is not None:
            item["temp_c"] = _to_decimal(temp)
        if snow is not None and float(snow) >= 0:
            item["fresh_snow_cm"] = _to_decimal(snow)
        if wind is not None and float(wind) >= 0:
            item["wind_kmh"] = _to_decimal(wind)
        if vis is not None and float(vis) >= 0:
            item["visibility_m"] = _to_decimal(vis)

        slots.append(item)
    return slots


def _has_semantic_change(existing: Dict[str, Any], incoming: Dict[str, Any]) -> bool:
    """Return True only if weather values or kind changed (ignoring fetched_at)."""
    for field in SEMANTIC_FIELDS:
        old_val = existing.get(field)
        new_val = incoming.get(field)
        if old_val != new_val:
            return True
    return False


def upsert_forecast_slot(table, slot: Dict[str, Any]) -> Tuple[str, int]:
    """
    Insert or update a single forecast slot in DynamoDB.
    Returns (action, version) where action is 'inserted', 'updated', or 'refreshed'.
    """
    key = {"resort_id": slot["resort_id"], "slot_utc": slot["slot_utc"]}
    existing = table.get_item(Key=key, ConsistentRead=True).get("Item")

    if not existing:
        slot_to_put = {**slot, "version": 1}
        table.put_item(Item=slot_to_put)
        return ("inserted", 1)

    current_version = int(existing.get("version", 1))
    if _has_semantic_change(existing, slot):
        new_version = current_version + 1
        slot_to_put = {**slot, "version": new_version}
        table.put_item(Item=slot_to_put)
        return ("updated", new_version)

    # Timestamp-only refresh: do NOT bump version (avoids spurious stream alerts)
    table.update_item(
        Key=key,
        UpdateExpression="SET fetched_at = :fa",
        ExpressionAttributeValues={":fa": slot["fetched_at"]},
    )
    return ("refreshed", current_version)


def sync_all_resorts(resorts_table=None, forecasts_table=None, fetch_fn=None) -> Dict[str, int]:
    """Fetch and persist hourly forecasts for all active resorts with coordinates."""
    r_table = resorts_table or _get_resorts_table()
    f_table = forecasts_table or _get_forecasts_table()
    fetcher = fetch_fn or fetch_open_meteo_hourly

    summary = {"resorts_processed": 0, "inserted": 0, "updated": 0, "refreshed": 0, "skipped": 0}
    scan_kwargs: Dict[str, Any] = {}

    while True:
        resp = r_table.scan(**scan_kwargs)
        for resort in resp.get("Items", []):
            if resort.get("active") is not True:
                continue
            lat = resort.get("latitude")
            lon = resort.get("longitude")
            if lat is None or lon is None:
                summary["skipped"] += 1
                continue

            raw = fetcher(float(lat), float(lon))
            slots = normalize_open_meteo_slots(resort["resort_id"], raw)
            for slot in slots:
                action, _ = upsert_forecast_slot(f_table, slot)
                summary[action] += 1
            summary["resorts_processed"] += 1

        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key

    return summary


def lambda_handler(event, context):
    """EventBridge scheduled entry point for forecast ingestion (F-3.24)."""
    stats = sync_all_resorts()
    return {
        "statusCode": 200,
        "body": json.dumps({"message": "Forecast sync completed", "stats": stats}),
    }