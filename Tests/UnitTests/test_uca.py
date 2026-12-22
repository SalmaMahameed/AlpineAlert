"""Offline unit tests: mocks replace AWS calls; no credentials/network needed."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ServerSide"))
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
for key in ("USERS_TABLE", "REPORTS_TABLE", "INTERACTIONS_TABLE", "PHOTOS_BUCKET", "POOL_ID", "CLIENT_ID"):
    os.environ["UCA_" + key] = "test-" + key.lower()

os.environ["ALPINE_RESORTS_TABLE"] = "test-resorts"

from Common import uca_core as core
from Admin import uca_admin as admin
from Community import uca_reports as reports
from Users import uca_users as users
from botocore.exceptions import ClientError
import uca_handler as handler


class UcaTests(unittest.TestCase):
    def event(self, route):
        return {"routeKey": route, "requestContext": {"authorizer": {"jwt": {"claims": {
            "sub": "user-1", "token_use": "id", "aud": core.client_id,
            "email": "test@example.invalid", "name": "Test User",
        }}}}}

    def test_group_parsing(self):
        self.assertIn("admins", core.group_names("[admins, skiers]"))
        self.assertNotIn("admins", core.group_names("[not-admins]"))

    def test_invalid_token(self):
        with self.assertRaises(core.ApiError) as error:
            core.actor_from({})
        self.assertEqual(error.exception.status, 401)

    def test_blocked_user(self):
        with patch.object(core.users, "get_item", return_value={"Item": {"status": "blocked"}}):
            with self.assertRaises(core.ApiError) as error:
                core.actor_from(self.event("GET /users/me"))
        self.assertEqual(error.exception.status, 403)

    def test_admin_check(self):
        with self.assertRaises(core.ApiError):
            core.require_admin({"role": "user"})

    def test_stale_admin_role(self):
        with patch.object(core.cognito, "get_paginator") as paginator:
            paginator.return_value.paginate.return_value = [{"Users": []}]
            with self.assertRaises(core.ApiError):
                core.require_admin({"role": "admin", "user_id": "former-admin"})

    def test_route_rejects_regular_user(self):
        with patch.object(handler, "actor_from", return_value={"role": "user"}):
            result = handler.lambda_handler(self.event("GET /admin/stats"), None)
        self.assertEqual(result["statusCode"], 403)

    def test_me_route(self):
        with patch.object(handler, "actor_from", return_value={"user_id": "user-1", "role": "user"}):
            result = handler.lambda_handler(self.event("GET /users/me"), None)
        self.assertEqual(json.loads(result["body"])["user_id"], "user-1")

    def test_invalid_body(self):
        with self.assertRaises(core.ApiError):
            core.body_of({"body": "[]"})

    def test_required_field(self):
        with self.assertRaises(core.ApiError):
            core.required_text({"title": " "}, "title", 120)

    def test_expired_report_not_visible(self):
        self.assertFalse(reports.visible({"status": "published", "expires_at": core.now() - 1}))
        self.assertTrue(reports.visible({"status": "published", "expires_at": core.now() + 100}))

    def test_removed_report_not_visible(self):
        self.assertFalse(reports.visible({"status": "removed", "expires_at": core.now() + 100}))

    def test_invalid_category(self):
        with self.assertRaises(core.ApiError):
            reports.fields({"user_id": "a"}, {"category": "invalid"})

    def test_photo_ownership(self):
        with self.assertRaises(core.ApiError):
            reports.verified_photo({"user_id": "a"}, "reports/b/photo.png")

    def test_invalid_photo_type(self):
        with self.assertRaises(core.ApiError):
            reports.upload_request({"user_id": "a"}, {"content_type": "text/html"})

    def test_report_owner(self):
        with patch.object(reports, "get_report", return_value={"author_id": "other"}):
            with self.assertRaises(core.ApiError) as error:
                reports.change_report({"user_id": "a"}, "report")
        self.assertEqual(error.exception.status, 403)

    def test_own_vote_rejected(self):
        with patch.object(reports, "get_report", return_value={
            "author_id": "a", "status": "published", "expires_at": core.now() + 100
        }):
            with self.assertRaises(core.ApiError):
                reports.interact({"user_id": "a"}, "r", "vote", {"vote": "up"})

    def test_vote_transaction_and_duplicate(self):
        item = {"author_id": "other", "status": "published", "expires_at": core.now() + 100}
        with patch.object(reports, "get_report", return_value=item), patch.object(reports.db_client, "transact_write_items") as write:
            reports.interact({"user_id": "a"}, "r", "vote", {"vote": "up"})
            self.assertEqual(len(write.call_args.kwargs["TransactItems"]), 2)
            write.side_effect = ClientError({"Error": {"Code": "TransactionCanceledException", "Message": "duplicate"}}, "TransactWriteItems")
            with self.assertRaises(core.ApiError) as error:
                reports.interact({"user_id": "a"}, "r", "vote", {"vote": "up"})
            self.assertEqual(error.exception.status, 409)

    def test_admin_block_protected(self):
        with patch.object(users, "cognito_admin_ids", return_value={"admin-2"}):
            with self.assertRaises(core.ApiError) as error:
                users.set_user_status({"user_id": "admin-1"}, "admin-2", {"status": "blocked"})
        self.assertEqual(error.exception.status, 403)

    # F-1.8, F-1.17, F-1.23
    def test_feed_and_admin_history_have_different_visibility(self):
        live = {"report_id": "live", "status": "published", "flags": 2,
                "expires_at": 125, "created_at": 90}
        rows = [live, {**live, "report_id": "new", "created_at": 95},
                {**live, "report_id": "past", "expires_at": 100},
                {**live, "report_id": "removed", "status": "removed"}]
        with patch.object(reports, "now", return_value=100), patch.object(reports, "scan_all", return_value=rows):
            feed = reports.list_reports()
            history = reports.list_reports(admin=True)
        self.assertEqual([r["report_id"] for r in feed], ["new", "live"])
        self.assertTrue(all("flags" not in r for r in feed))
        self.assertEqual(len(history), 4)
        self.assertEqual(history[0]["flags"], 2)
        self.assertTrue(next(r["expired"] for r in history if r["report_id"] == "past"))

    # F-1.11
    def test_photo_size_boundary(self):
        key = "reports/a/image.png"
        with patch.object(reports.s3, "head_object") as metadata:
            for size in (0, reports.MAX_IMAGE_SIZE + 1):
                metadata.return_value = {"ContentType": "image/png", "ContentLength": size}
                with self.assertRaises(core.ApiError):
                    reports.verified_photo({"user_id": "a"}, key)
            metadata.return_value = {"ContentType": "image/png", "ContentLength": reports.MAX_IMAGE_SIZE}
            self.assertEqual(reports.verified_photo({"user_id": "a"}, key), key)

    # F-1.15
    def test_edit_removes_queue_when_report_type_changes(self):
        item = {"author_id": "u", "status": "published", "expires_at": core.now() + 3600, "queue_minutes": 12}
        patch_body = {"title": "Snow", "description": "Fresh", "category": "snow", "resort_id": "demo-a"}
        with patch.object(reports, "get_report", return_value=item), \
                patch.object(reports, "get_resort", return_value={"name": "A"}), \
                patch.object(reports.reports, "update_item", return_value={"Attributes": item}) as update:
            reports.change_report({"user_id": "u"}, "r", patch_body)
        args = update.call_args.kwargs
        self.assertIn("REMOVE #q", args["UpdateExpression"])
        self.assertEqual(args["ExpressionAttributeNames"]["#q"], "queue_minutes")
        self.assertNotIn("photo_key", args["ExpressionAttributeNames"].values())

    # F-1.18
    def test_dashboard_counts_match_report_filters(self):
        live = {"status": "published", "flags": 0, "expires_at": 200}
        items = [live, {**live, "flags": 3}, {**live, "expires_at": 100},
                 {**live, "status": "removed"}, {**live, "status": "deleted"}]
        with patch.object(admin, "now", return_value=100), patch.object(admin, "scan_all", return_value=items), \
                patch.object(admin, "list_users", return_value=[{"status": "active"}, {"status": "blocked"}]):
            self.assertEqual(admin.stats(), {"users": 2, "blocked": 1, "published": 2,
                                             "expired": 1, "removed": 1, "flagged": 1})

    # F-1.21, F-1.22
    def test_status_change_rejects_self_and_unknown_user(self):
        actor = {"user_id": "admin"}
        with patch.object(users, "cognito_admin_ids", return_value=set()), \
                patch.object(users, "list_users", return_value=[]), patch.object(users.users, "update_item") as update:
            for target, code in [("admin", 403), ("unknown", 404)]:
                with self.assertRaises(core.ApiError) as error:
                    users.set_user_status(actor, target, {"status": "blocked"})
                self.assertEqual(error.exception.status, code)
            update.assert_not_called()

    # F-1.24, F-1.25
    def test_moderation_limited_to_supported_operations(self):
        item = {"status": "removed", "expires_at": core.now() + 60}
        with patch.object(admin, "get_report", return_value=item), patch.object(admin.reports, "update_item") as update:
            for action, code in [("approve", 400), ("archive", 400), ("remove", 409)]:
                with self.assertRaises(core.ApiError) as error:
                    admin.moderate("r", {"action": action})
                self.assertEqual(error.exception.status, code)
            update.assert_not_called()
            update.return_value = {"Attributes": {**item, "flags": 0}}
            result = admin.moderate("r", {"action": "dismiss_flags"})
            self.assertEqual(result["status"], "removed")
            self.assertNotIn("#s", update.call_args.kwargs["UpdateExpression"])


if __name__ == "__main__":
    unittest.main()
