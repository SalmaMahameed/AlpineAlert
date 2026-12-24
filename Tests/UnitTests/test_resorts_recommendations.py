"""
Unit tests for Roi Gisman's Resorts & Recommendations module.
Uses in-memory fake DynamoDB tables (no AWS credentials required).
"""

import unittest
from decimal import Decimal
from unittest.mock import MagicMock

from Forecasts.forecast_fetcher import (
    normalize_open_meteo_slots,
    upsert_forecast_slot,
)
from Recommendations.recommendations_service import (
    compute_recommendations,
    score_single_resort,
)
from Resorts.resorts_service import (
    get_active_resort,
    list_active_resorts,
    validate_resort_id,
)


class FakeTable:
    def __init__(self, items=None, key_fields=("resort_id",)):
        self.items = list(items or [])
        self.key_fields = key_fields

    def _matches_key(self, item, key):
        return all(item.get(k) == key.get(k) for k in self.key_fields)

    def scan(self, **kwargs):
        return {"Items": list(self.items)}

    def get_item(self, Key, ConsistentRead=False):
        for item in self.items:
            if self._matches_key(item, Key):
                return {"Item": dict(item)}
        return {}

    def put_item(self, Item):
        for i, existing in enumerate(self.items):
            if all(existing.get(k) == Item.get(k) for k in self.key_fields):
                self.items[i] = dict(Item)
                return
        self.items.append(dict(Item))

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues):
        for item in self.items:
            if self._matches_key(item, Key):
                if ":fa" in ExpressionAttributeValues:
                    item["fetched_at"] = ExpressionAttributeValues[":fa"]
                return

    def query(self, **kwargs):
        return {"Items": list(self.items)}


class TestResortsService(unittest.TestCase):
    def test_validate_resort_id(self):
        self.assertTrue(validate_resort_id("val-thorens"))
        self.assertTrue(validate_resort_id("zermatt"))
        self.assertFalse(validate_resort_id("Val Thorens"))
        self.assertFalse(validate_resort_id("bad_id!"))

    def test_list_and_get_active_resorts(self):
        tbl = FakeTable(
            items=[
                {
                    "resort_id": "val-thorens",
                    "name": "Val Thorens",
                    "country": "France",
                    "region": "Savoie",
                    "time_zone": "Europe/Paris",
                    "supported_levels": ["BEGINNER", "INTERMEDIATE", "ADVANCED"],
                    "active": True,
                },
                {
                    "resort_id": "closed-site",
                    "name": "Closed Site",
                    "country": "France",
                    "region": "Alps",
                    "time_zone": "Europe/Paris",
                    "supported_levels": ["ADVANCED"],
                    "active": False,
                },
            ]
        )
        res = list_active_resorts(table=tbl)
        self.assertEqual(len(res["items"]), 1)
        self.assertEqual(res["items"][0]["resort_id"], "val-thorens")
        self.assertIsNone(get_active_resort("closed-site", table=tbl))


class TestForecastFetcher(unittest.TestCase):
    def test_upsert_bumps_version_only_on_semantic_change(self):
        tbl = FakeTable(key_fields=("resort_id", "slot_utc"))
        base_slot = {
            "resort_id": "val-thorens",
            "slot_utc": 1766534400,
            "fetched_at": 1000,
            "source": "open-meteo",
            "kind": "FORECAST",
            "fresh_snow_cm": Decimal("2.5"),
        }

        action1, v1 = upsert_forecast_slot(tbl, base_slot)
        self.assertEqual((action1, v1), ("inserted", 1))

        # Timestamp-only refresh should NOT bump version
        same_weather = {**base_slot, "fetched_at": 2000}
        action2, v2 = upsert_forecast_slot(tbl, same_weather)
        self.assertEqual((action2, v2), ("refreshed", 1))

        # Weather value change SHOULD bump version
        new_weather = {**base_slot, "fetched_at": 3000, "fresh_snow_cm": Decimal("8.0")}
        action3, v3 = upsert_forecast_slot(tbl, new_weather)
        self.assertEqual((action3, v3), ("updated", 2))

    def test_normalize_omits_missing_metrics(self):
        raw = {
            "hourly": {
                "time": ["2026-12-24T12:00"],
                "temperature_2m": [-5.0],
                "snowfall": [None],
                "wind_speed_10m": [15.0],
                "visibility": [None],
            }
        }
        slots = normalize_open_meteo_slots("zermatt", raw, fetched_at=1234)
        self.assertEqual(len(slots), 1)
        self.assertNotIn("fresh_snow_cm", slots[0])
        self.assertNotIn("visibility_m", slots[0])
        self.assertEqual(slots[0]["wind_kmh"], Decimal("15.0"))


class TestRecommendationsService(unittest.TestCase):
    def test_score_unavailable_when_no_slots(self):
        rec = score_single_resort(
            resort={"resort_id": "zermatt", "supported_levels": ["ADVANCED"]},
            slots=[],
            ski_level="INTERMEDIATE",
            preferences={},
            queue_minutes=None,
            window_start_utc=0,
            window_end_utc=86400,
        )
        self.assertFalse(rec["available"])
        self.assertIsNone(rec["score"])
        self.assertIsNone(rec["queue_minutes"])

    def test_compute_recommendations_ranks_descending(self):
        resorts_tbl = FakeTable(
            items=[
                {
                    "resort_id": "val-thorens",
                    "name": "Val Thorens",
                    "supported_levels": ["BEGINNER", "INTERMEDIATE", "ADVANCED"],
                    "active": True,
                }
            ]
        )
        forecasts_tbl = FakeTable(
            items=[
                {
                    "resort_id": "val-thorens",
                    "slot_utc": 1766534400,
                    "fetched_at": 1766530000,
                    "fresh_snow_cm": Decimal("18.0"),
                    "wind_kmh": Decimal("10.0"),
                    "visibility_m": Decimal("5000"),
                }
            ],
            key_fields=("resort_id", "slot_utc"),
        )
        res = compute_recommendations(
            body={
                "start_date": "2026-12-24",
                "end_date": "2026-12-25",
                "trip_type": "PERSONAL",
                "ski_level": "INTERMEDIATE",
            },
            resorts_table=resorts_tbl,
            forecasts_table=forecasts_tbl,
            queue_lookup=lambda rid: 10.0,
        )
        self.assertEqual(len(res["items"]), 1)
        self.assertTrue(res["items"][0]["available"])
        self.assertGreater(res["items"][0]["score"], 70.0)


if __name__ == "__main__":
    unittest.main()