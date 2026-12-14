"""Tests for beta fair-use limits."""

import os
import tempfile
import unittest
from unittest import mock

from app.utils.fair_use import (
    check_upload_allowed,
    max_storage_bytes_per_user,
    max_upload_bytes,
    site_display_limits,
    user_upload_dir_bytes,
)


class FairUseTests(unittest.TestCase):
    def test_max_upload_default(self):
        self.assertEqual(max_upload_bytes(), 100 * 1024 * 1024)

    def test_site_display_limits_match_defaults(self):
        # Other test modules raise the daily job limit for the whole process; this checks the shipped defaults.
        with mock.patch.dict(os.environ):
            for name in [k for k in os.environ if k.startswith("FAIR_USE_")]:
                del os.environ[name]
            limits = site_display_limits()
        self.assertEqual(limits["upload_mb"], 100)
        self.assertEqual(limits["storage_gb"], 2)
        self.assertEqual(limits["max_concurrent_jobs"], 2)
        self.assertEqual(limits["max_jobs_per_day"], 50)

    def test_storage_dir_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(user_upload_dir_bytes(99, uploads_root=tmp), 0)

    def test_upload_rejects_oversize_file(self):
        with self.assertRaises(Exception) as ctx:
            check_upload_allowed(user_id=1, new_file_bytes=max_upload_bytes() + 1)
        self.assertEqual(ctx.exception.status_code, 413)

    def test_upload_rejects_when_storage_full(self):
        with tempfile.TemporaryDirectory() as tmp:
            user_dir = os.path.join(tmp, "user_1")
            os.makedirs(user_dir)
            chunk = b"x" * (1024 * 1024)
            with open(os.path.join(user_dir, "big.bin"), "wb") as f:
                f.write(chunk)
            cap = max_storage_bytes_per_user()
            with self.assertRaises(Exception) as ctx:
                check_upload_allowed(
                    user_id=1,
                    new_file_bytes=cap - user_upload_dir_bytes(1, tmp) + 1,
                    uploads_root=tmp,
                )
            self.assertEqual(ctx.exception.status_code, 413)


if __name__ == "__main__":
    unittest.main()
