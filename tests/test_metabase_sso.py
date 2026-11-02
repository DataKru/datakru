"""DataKru login can open Metabase without a second password."""

from __future__ import annotations

import os
import unittest
from unittest.mock import MagicMock, patch

from app.services.metabase_auth_service import MetabaseAuthService


class BridgePasswordTests(unittest.TestCase):
    def test_bridge_password_is_stable_and_meets_complexity(self):
        with patch.dict(os.environ, {"SECRET_KEY": "unit-test-secret"}, clear=False):
            service = MetabaseAuthService()
            first = service._bridge_password(7, "Ada@DataKru.com")
            second = service._bridge_password(7, "ada@datakru.com")
        self.assertEqual(first, second)
        self.assertGreaterEqual(len(first), 8)
        self.assertTrue(any(c.isdigit() for c in first))
        self.assertTrue(any(c.isupper() for c in first))
        self.assertTrue(any(c.islower() for c in first))
        self.assertNotEqual(first, service._bridge_password(8, "ada@datakru.com"))


class EnsureSessionTests(unittest.TestCase):
    def test_existing_user_gets_password_refreshed_then_session(self):
        service = MetabaseAuthService()
        service.create_metabase_user = MagicMock(
            return_value={"id": 19, "email": "ada@datakru.com", "already_exists": True}
        )
        service.set_user_password = MagicMock(return_value=True)
        service.get_user_session = MagicMock(return_value="mb-session-token")

        result = service.ensure_user_session(
            datakru_user_id=7,
            email="ada@datakru.com",
            first_name="Ada",
            last_name="Kru",
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["session_token"], "mb-session-token")
        service.set_user_password.assert_called_once()
        self.assertEqual(service.set_user_password.call_args.args[0], 19)

    def test_new_user_skips_password_reset(self):
        service = MetabaseAuthService()
        service.create_metabase_user = MagicMock(
            return_value={"id": 21, "email": "new@datakru.com"}
        )
        service.set_user_password = MagicMock(return_value=True)
        service.get_user_session = MagicMock(return_value="new-session")

        result = service.ensure_user_session(
            datakru_user_id=3,
            email="new@datakru.com",
            first_name="New",
            last_name="User",
        )

        self.assertTrue(result["success"])
        service.set_user_password.assert_not_called()
        service.get_user_session.assert_called_once()


if __name__ == "__main__":
    unittest.main()
