"""Analytics + lineage wiring: health schema, dashboard list, file search."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from app.services.metabase_auth_service import MetabaseAuthService
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.utils.observability_urls import (
    lineage_storage_path,
    marquez_api_url,
    metabase_api_url,
    metabase_public_url,
)


class ObservabilityUrlTests(unittest.TestCase):
    def test_internal_urls_win_for_api_public_urls_stay_external(self):
        env = {
            "METABASE_URL": "https://metabase.datakru.com",
            "METABASE_INTERNAL_URL": "http://metabase:3000",
            "MARQUEZ_API_URL": "https://api.marquez.datakru.com",
            "MARQUEZ_INTERNAL_URL": "http://marquez:5000",
            "LINEAGE_STORAGE_PATH": "/app/uploads/lineage_data",
        }
        with patch.dict(os.environ, env, clear=False):
            self.assertEqual(metabase_public_url(), "https://metabase.datakru.com")
            self.assertEqual(metabase_api_url(), "http://metabase:3000")
            self.assertEqual(marquez_api_url(), "http://marquez:5000")
            self.assertEqual(lineage_storage_path(), "/app/uploads/lineage_data")


class MetabaseHealthTests(unittest.TestCase):
    def test_unhealthy_payload_always_includes_url(self):
        with patch.dict(
            os.environ,
            {
                "METABASE_URL": "https://metabase.datakru.com",
                "METABASE_INTERNAL_URL": "http://metabase:3000",
            },
            clear=False,
        ):
            service = MetabaseAuthService()
            with patch(
                "app.services.metabase_auth_service.requests.get",
                side_effect=ConnectionError("Connection refused"),
            ):
                result = service.health_check()
        self.assertFalse(result["healthy"])
        self.assertEqual(result["url"], "https://metabase.datakru.com")
        self.assertIn("error", result)


class DashboardListTests(unittest.TestCase):
    def test_list_endpoint_returns_dashboards_key(self):
        from app.routers import dashboards as dashboards_router

        user = MagicMock()
        user.id = 7
        dashboards_router.metabase_service.is_authenticated = MagicMock(return_value=True)
        dashboards_router.metabase_service.list_dashboards = MagicMock(
            return_value=[{"id": 12, "name": "Sales"}]
        )
        dashboards_router.metabase_service.list_databases = MagicMock(return_value=[])
        dashboards_router.warehouse_service.get_user_tables = MagicMock(return_value=[])

        import asyncio

        payload = asyncio.run(dashboards_router.list_dashboards(current_user=user))
        body = payload.body.decode("utf-8")
        self.assertIn('"dashboards"', body)
        self.assertIn("Sales", body)


class LineageSearchTests(unittest.TestCase):
    def test_search_finds_ingested_file(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tracker = DataKruLineageTracker(
            storage_path=tmp.name,
            marquez_url="http://127.0.0.1:9",
        )
        tracker.track_data_ingestion(
            file_name="orders.csv",
            file_path="/tmp/orders.csv",
            file_size=128,
            columns=["id", "amount"],
            row_count=2,
            user_id="1",
        )
        result = tracker.get_data_lineage("orders.csv")
        self.assertEqual(result["status"], "success")
        self.assertTrue(result["jobs"] or result["datasets"])
        self.assertIn("orders.csv", result["matches"])

    def test_lineage_health_does_not_call_missing_client_method(self):
        from app.routers import lineage as lineage_router

        lineage_router.lineage_tracker.client.ping_marquez = MagicMock(return_value=True)
        import asyncio

        payload = asyncio.run(lineage_router.lineage_health_check())
        body = payload.body.decode("utf-8")
        self.assertIn('"marquez_connected":true', body)


class NetworkPolicyTests(unittest.TestCase):
    def test_app_can_reach_metabase_and_marquez(self):
        policy_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "k8s",
            "base",
            "network-policies.yaml",
        )
        with open(policy_path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("name: allow-app-to-metabase", text)
        self.assertIn("name: allow-app-to-marquez", text)
        self.assertIn("app: metabase", text)
        self.assertIn("app: marquez", text)


if __name__ == "__main__":
    unittest.main()
