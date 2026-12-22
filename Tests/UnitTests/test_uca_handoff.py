"""Offline checks for shared profiles, access changes and resort data."""
import json
import unittest
from decimal import Decimal
from unittest.mock import patch

import test_uca
from test_uca import ClientError, core, handler, reports


class UcaHandoffTests(unittest.TestCase):
    # INT-05 / F-1.4, F-1.7. Authentication must leave shared profile fields alone.
    def test_me_preserves_preferences_and_presence(self):
        event = test_uca.UcaTests().event("GET /users/me")
        profile = {
            "user_id": "user-1", "name": "Edited name", "email": "test@example.invalid",
            "role": "user", "status": "active", "ski_level": "INTERMEDIATE",
            "preferences": {"weights": {"snow": Decimal("0.5"), "wind": Decimal("0.2"),
                                        "visibility": Decimal("0.3")}},
            "present_resort_id": "demo-resort-a", "present_until": Decimal("1800000000"),
        }
        with patch.object(core, "users") as table:
            table.get_item.return_value = {"Item": profile}
            table.update_item.return_value = {"Attributes": profile}
            response = handler.lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        data = json.loads(response["body"])
        self.assertEqual(data["preferences"]["weights"], {"snow": 0.5, "wind": 0.2, "visibility": 0.3})
        self.assertEqual(data["present_until"], 1800000000)
        update = table.update_item.call_args.kwargs
        self.assertEqual(update["ReturnValues"], "ALL_NEW")
        for field in ("preferences", "ski_level", "present_resort_id", "present_until"):
            self.assertNotIn(field, update["UpdateExpression"])
            self.assertNotIn(field, update["ExpressionAttributeNames"].values())

    # INT-02 / F-1.7, F-1.21. A block can happen after the read but before the write.
    def test_concurrent_block_stops_catalog_access(self):
        event = test_uca.UcaTests().event("GET /resorts")
        failure = ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "UpdateItem")
        with patch.object(core, "users") as table, patch.object(handler, "list_catalog") as catalog:
            table.get_item.return_value = {"Item": {"status": "active"}}
            table.update_item.side_effect = failure
            response = handler.lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 403)
        update = table.update_item.call_args.kwargs
        self.assertIn("#s = :active", update["ConditionExpression"])
        self.assertEqual(update["ExpressionAttributeNames"]["#s"], "status")
        self.assertEqual(update["ExpressionAttributeValues"][":active"], "active")
        catalog.assert_not_called()

    # INT-02 / F-1.7, F-1.21, F-1.22. Recheck the same session on every request.
    def test_block_and_unblock_take_effect_with_the_same_claims(self):
        event = test_uca.UcaTests().event("GET /reports")
        user = {"user_id": "user-1", "status": "active", "role": "user"}
        with patch.object(core, "users") as table, patch.object(handler, "list_reports") as feed:
            table.update_item.return_value = {"Attributes": user}
            feed.return_value = []
            for status, expected in [("active", 200), ("blocked", 403), ("active", 200)]:
                table.get_item.return_value = {"Item": {**user, "status": status}}
                result = handler.lambda_handler(event, None)
                self.assertEqual(result["statusCode"], expected)
                if status == "blocked":
                    feed.assert_called_once()
                    table.update_item.assert_called_once()
        self.assertEqual(feed.call_count, 2)
        self.assertEqual(table.get_item.call_count, 3)
        for read in table.get_item.call_args_list:
            self.assertEqual(read.kwargs, {"Key": {"user_id": "user-1"}, "ConsistentRead": True})

    # INT-04 / F-1.8, F-1.9, F-1.17. An index may still reference old report versions.
    def test_filtered_feed_rechecks_all_index_pages(self):
        event = test_uca.UcaTests().event("GET /reports")
        event["queryStringParameters"] = {"resort_id": "demo-resort-a"}
        user = {"user_id": "user-1", "role": "user", "status": "active"}
        base = {"resort_id": "demo-resort-a", "status": "published", "created_at": 70,
                "expires_at": 101, "flags": 1}
        rows = {
            "old": {**base, "report_id": "old"},
            "moved": {**base, "report_id": "moved", "resort_id": "demo-resort-b"},
            "expired": {**base, "report_id": "expired", "expires_at": 100},
            "new": {**base, "report_id": "new", "created_at": 90},
        }
        cursor = {"report_id": "moved", "resort_id": "demo-resort-a", "created_at": 70}
        with patch.object(core, "users") as accounts, patch.object(reports, "reports") as table, \
                patch.object(reports, "now", return_value=100):
            accounts.get_item.return_value = {"Item": user}
            accounts.update_item.return_value = {"Attributes": user}
            table.query.side_effect = [
                {"Items": [{"report_id": "old"}, {"report_id": "moved"}], "LastEvaluatedKey": cursor},
                {"Items": [{"report_id": "expired"}, {"report_id": "missing"}, {"report_id": "new"}]},
            ]
            table.get_item.side_effect = lambda Key, ConsistentRead: {"Item": rows.get(Key["report_id"])}
            result = handler.lambda_handler(event, None)
        self.assertEqual(result["statusCode"], 200)
        items = json.loads(result["body"])["items"]
        self.assertEqual([item["report_id"] for item in items], ["new", "old"])
        self.assertTrue(all("flags" not in item for item in items))
        self.assertEqual(table.query.call_args.kwargs["ExclusiveStartKey"], cursor)
        self.assertTrue(all(read.kwargs["ConsistentRead"] for read in table.get_item.call_args_list))
        table.scan.assert_not_called()

    # INT-04 / F-1.10, F-2.11, F-2.15. Zero minutes is a measurement, not missing data.
    def test_rankable_queues_include_both_limits_and_skip_absent_values(self):
        base = {"resort_id": "demo-resort-a", "category": "crowd", "flags": 0,
                "status": "published", "created_at": 90, "expires_at": 101}
        rows = [
            {**base, "report_id": "zero", "queue_minutes": 0},
            {**base, "report_id": "max", "queue_minutes": 600},
            {**base, "report_id": "empty"},
            {**base, "report_id": "high", "queue_minutes": 601},
            {**base, "report_id": "negative", "queue_minutes": -1},
            {**base, "report_id": "snow", "category": "snow", "queue_minutes": 15},
            {**base, "report_id": "expired", "queue_minutes": 12, "expires_at": 100},
        ]
        with patch.object(reports, "reports") as table, patch.object(reports, "now", return_value=100):
            table.query.return_value = {"Items": [{"report_id": row["report_id"]} for row in rows]}
            table.get_item.side_effect = [{"Item": row} for row in rows]
            result = reports.rankable_queue_reports("demo-resort-a")
        self.assertEqual(result, [
            {"report_id": "zero", "created_at": 90, "queue_minutes": 0},
            {"report_id": "max", "created_at": 90, "queue_minutes": 600},
        ])


if __name__ == "__main__":
    unittest.main()
