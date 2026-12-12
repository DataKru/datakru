"""Regression tests for Shift as-of inference and sales coverage."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from app.services.shift.dates import (  # noqa: E402
    SAMPLE_AS_OF_DATE,
    infer_as_of_from_inventory,
    validate_inventory_snapshot_date,
    validate_sales_coverage,
)


class ShiftDateInferenceTests(unittest.TestCase):
    def test_sample_constant(self):
        self.assertEqual(SAMPLE_AS_OF_DATE, "2026-03-07")

    def test_infer_single_snapshot_date(self):
        df = pd.DataFrame(
            {
                "product_id": ["P1", "P2"],
                "stock_quantity": [1, 2],
                "inventory_as_of": ["2026-04-01", "2026-04-01"],
            }
        )
        info = infer_as_of_from_inventory(df)
        self.assertEqual(info["as_of_date"], "2026-04-01")
        self.assertFalse(info["needs_confirmation"])

    def test_infer_asks_when_multiple_dates(self):
        df = pd.DataFrame(
            {
                "product_id": ["P1", "P2"],
                "stock_quantity": [1, 2],
                "snapshot_date": ["2026-04-01", "2026-04-08"],
            }
        )
        info = infer_as_of_from_inventory(df)
        self.assertEqual(info["as_of_date"], "2026-04-08")
        self.assertTrue(info["needs_confirmation"])

    def test_infer_asks_when_no_date_column(self):
        df = pd.DataFrame({"product_id": ["P1"], "stock_quantity": [1]})
        info = infer_as_of_from_inventory(df)
        self.assertIsNone(info["as_of_date"])
        self.assertTrue(info["needs_confirmation"])

    def test_sales_coverage_full_partial_empty(self):
        sales = pd.DataFrame(
            {
                "sale_date": ["2026-03-01", "2026-03-05", "2026-03-07"],
                "units_sold": [1, 1, 1],
            }
        )
        full = validate_sales_coverage(
            sales, date_column="sale_date", as_of_date="2026-03-07", lookback_days=7
        )
        self.assertEqual(full["status"], "full")

        partial = validate_sales_coverage(
            sales, date_column="sale_date", as_of_date="2026-03-10", lookback_days=7
        )
        self.assertEqual(partial["status"], "partial")

        empty = validate_sales_coverage(
            sales, date_column="sale_date", as_of_date="2026-05-01", lookback_days=7
        )
        self.assertEqual(empty["status"], "empty")

    def test_file_min_max_alone_does_not_prove_full_coverage(self):
        # Export spans far outside the window but only one day lands inside it.
        sales = pd.DataFrame(
            {
                "sale_date": ["2026-01-01", "2026-03-05", "2026-12-31"],
                "units_sold": [9, 1, 9],
            }
        )
        coverage = validate_sales_coverage(
            sales, date_column="sale_date", as_of_date="2026-03-07", lookback_days=7
        )
        self.assertEqual(coverage["status"], "partial")
        self.assertIn("do not prove", coverage["message"].lower())

    def test_unknown_coverage_when_dates_unparseable(self):
        sales = pd.DataFrame({"sale_date": ["not-a-date"], "units_sold": [1]})
        unknown = validate_sales_coverage(
            sales, date_column="sale_date", as_of_date="2026-03-07", lookback_days=7
        )
        self.assertEqual(unknown["status"], "unknown")

    def test_inventory_snapshot_mismatch(self):
        inv = pd.DataFrame({"inventory_as_of": ["2026-03-07"], "stock_quantity": [1]})
        ok = validate_inventory_snapshot_date(
            inv, date_column="inventory_as_of", as_of_date="2026-03-07"
        )
        self.assertEqual(ok["status"], "ok")
        bad = validate_inventory_snapshot_date(
            inv, date_column="inventory_as_of", as_of_date="2026-03-08"
        )
        self.assertEqual(bad["status"], "mismatch")


if __name__ == "__main__":
    unittest.main()
