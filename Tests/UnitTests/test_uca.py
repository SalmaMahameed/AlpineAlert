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


if __name__ == "__main__":
    unittest.main()
