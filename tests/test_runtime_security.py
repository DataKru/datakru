"""Tests for production security helpers."""

import os
import unittest

from app.utils import runtime_security


class RuntimeSecurityTests(unittest.TestCase):
    def tearDown(self):
        for key in (
            "ENVIRONMENT",
            "SECRET_KEY",
            "MYSQL_USER",
            "MYSQL_PASSWORD",
            "MYSQL_DATABASE",
            "COOKIE_SECURE",
            "CORS_ALLOW_ORIGINS",
        ):
            os.environ.pop(key, None)

    def test_prod_rejects_default_secret(self):
        os.environ["ENVIRONMENT"] = "production"
        os.environ["MYSQL_USER"] = "u"
        os.environ["MYSQL_PASSWORD"] = "p"
        os.environ["MYSQL_DATABASE"] = "d"
        os.environ["SECRET_KEY"] = "your-secret-key-change-this-in-production"
        with self.assertRaises(RuntimeError):
            runtime_security.validate_production_config()

    def test_prod_accepts_real_secret(self):
        os.environ["ENVIRONMENT"] = "production"
        os.environ["MYSQL_USER"] = "u"
        os.environ["MYSQL_PASSWORD"] = "p"
        os.environ["MYSQL_DATABASE"] = "d"
        os.environ["SECRET_KEY"] = "a" * 32
        runtime_security.validate_production_config()

    def test_cors_prod_default(self):
        os.environ["ENVIRONMENT"] = "production"
        origins = runtime_security.cors_allow_origins()
        self.assertIn("https://datakru.com", origins)
        self.assertNotIn("*", origins)

    def test_cookie_secure_in_prod(self):
        os.environ["ENVIRONMENT"] = "production"
        self.assertTrue(runtime_security.cookie_secure())
        params = runtime_security.session_cookie_params(max_age_seconds=3600)
        self.assertTrue(params["httponly"])
        self.assertTrue(params["secure"])


if __name__ == "__main__":
    unittest.main()
