"""Unit tests for Shift mapping proposer and stockout metrics."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from app.services.shift.mapping_proposer import (  # noqa: E402
    propose_sales_and_inventory_mappings,
    validate_confirmed_mapping,
)
from app.services.shift.metrics import compute_stockout_brief, diff_briefs  # noqa: E402
from app.services.shift.planner import interpret_goal, match_stockout_goal  # noqa: E402
from app.utils.user_paths import UserPathError, resolve_user_upload  # noqa: E402


class ShiftPlannerTests(unittest.TestCase):
    def test_matches_stockout_goal(self):
        goal = (
            "Use my sales and inventory files to show which products could run out "
            "in the next seven days."
        )
        self.assertTrue(match_stockout_goal(goal))
        plan = interpret_goal(goal)
        self.assertTrue(plan.supported)
        self.assertEqual(plan.matched_outcome, "seven_day_stockout_risk")

    def test_rejects_unrelated_goal(self):
        plan = interpret_goal("draw a pie chart of marketing spend")
        self.assertFalse(plan.supported)


class ShiftMappingTests(unittest.TestCase):
    def test_proposes_canonical_and_alias_columns(self):
        sales, inv, needs = propose_sales_and_inventory_mappings(
            ["product_id", "sale_date", "units_sold"],
            ["product_id", "stock_quantity", "inventory_as_of"],
        )
        self.assertFalse(needs)
        self.assertEqual(sales[0].source_column, "product_id")

        sales_b, inv_b, needs_b = propose_sales_and_inventory_mappings(
            ["sku", "txn_date", "sold_qty"],
            ["sku", "qty_on_hand", "snapshot_date"],
        )
        self.assertEqual(sales_b[0].source_column, "sku")
        self.assertEqual(inv_b[1].source_column, "qty_on_hand")
        # Alias names may still ask for confirmation depending on confidence band
        self.assertIsNotNone(sales_b[2].source_column)

    def test_validate_mapping_rejects_missing_column(self):
        err = validate_confirmed_mapping(
            {
                "sales": {"product_id": "sku", "sale_date": "txn_date", "units_sold": "sold_qty"},
                "inventory": {
                    "product_id": "sku",
                    "stock_quantity": "qty_on_hand",
                    "inventory_as_of": "snapshot_date",
                },
            },
            ["sku", "txn_date", "sold_qty"],
            ["sku", "snapshot_date"],
        )
        self.assertIsNotNone(err)
        self.assertIn("qty_on_hand", err)


class ShiftMetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = REPO_ROOT / "tests" / "fixtures" / "shift"
        cls.sales = pd.read_csv(fixture / "fixture_a" / "sales.csv")
        cls.inventory = pd.read_csv(fixture / "fixture_a" / "inventory.csv")
        cls.inventory_d = pd.read_csv(fixture / "fixture_d" / "inventory.csv")
        with open(fixture / "golden_brief_a.json", encoding="utf-8") as f:
            cls.golden = json.load(f)

    def test_golden_brief_a(self):
        brief = compute_stockout_brief(
            self.sales,
            self.inventory,
            lookback_days=7,
            risk_days=7,
            as_of_date="2026-12-13",
        )
        by_id = {r["product_id"]: r for r in brief["rows"]}
        self.assertEqual(
            [r["product_id"] for r in brief["rows"] if r["at_risk"]],
            self.golden["at_risk_product_ids"],
        )
        for pid, expected in self.golden["expected_rows"].items():
            row = by_id[pid]
            self.assertEqual(row["at_risk"], expected["at_risk"], pid)
            self.assertEqual(row["incomplete"], expected["incomplete"], pid)
            self.assertEqual(row["stock_on_hand"], expected["stock_on_hand"], pid)
            self.assertEqual(row["sales_rate"], expected["sales_rate"], pid)
            self.assertEqual(row["days_remaining"], expected["days_remaining"], pid)

    def test_missing_sales_not_zero(self):
        brief = compute_stockout_brief(
            self.sales, self.inventory, lookback_days=7, risk_days=7, as_of_date="2026-12-13"
        )
        p4 = next(r for r in brief["rows"] if r["product_id"] == "P4")
        p5 = next(r for r in brief["rows"] if r["product_id"] == "P5")
        self.assertTrue(p4["incomplete"])
        self.assertIsNone(p4["sales_rate"])
        self.assertIn("no sales", p4["explanation"].lower())
        self.assertTrue(p5["incomplete"])
        self.assertEqual(p5["sales_rate"], 0.0)
        self.assertIn("zero", p5["explanation"].lower())

    def test_diff_on_updated_inventory(self):
        first = compute_stockout_brief(
            self.sales, self.inventory, lookback_days=7, risk_days=7, as_of_date="2026-12-13"
        )
        second = compute_stockout_brief(
            self.sales, self.inventory_d, lookback_days=7, risk_days=7, as_of_date="2026-12-14"
        )
        diff = diff_briefs(first["rows"], second["rows"])
        self.assertEqual(diff["newly_at_risk"], self.golden["fixture_d_diff"]["newly_at_risk"])
        self.assertEqual(diff["cleared_risk"], self.golden["fixture_d_diff"]["cleared_risk"])
        self.assertEqual(diff["still_at_risk"], self.golden["fixture_d_diff"]["still_at_risk"])

    def test_mixed_inventory_dates_use_selected_as_of_only(self):
        """Regression: a Dec-7 brief must not pull Dec-8 stock from a mixed file."""
        mixed = pd.concat(
            [
                self.inventory.assign(inventory_as_of="2026-12-13"),
                self.inventory_d.assign(inventory_as_of="2026-12-14"),
            ],
            ignore_index=True,
        )
        # P2 is 20 on Dec 13 and 5 on Dec 14 — wrong snapshot flips cover from 20 → ~2.9 days.
        brief_day7 = compute_stockout_brief(
            self.sales, mixed, lookback_days=7, risk_days=7, as_of_date="2026-12-13"
        )
        by_id = {r["product_id"]: r for r in brief_day7["rows"]}
        self.assertEqual(by_id["P2"]["stock_on_hand"], 20.0)
        self.assertEqual(by_id["P2"]["days_remaining"], 20.0)
        self.assertFalse(by_id["P2"]["at_risk"])
        self.assertEqual(by_id["P1"]["stock_on_hand"], 10.0)
        self.assertEqual(by_id["P1"]["days_remaining"], 5.0)

        brief_day8 = compute_stockout_brief(
            self.sales, mixed, lookback_days=7, risk_days=7, as_of_date="2026-12-14"
        )
        by_id8 = {r["product_id"]: r for r in brief_day8["rows"]}
        self.assertEqual(by_id8["P2"]["stock_on_hand"], 5.0)
        self.assertTrue(by_id8["P2"]["at_risk"])

        with self.assertRaises(ValueError) as ctx:
            compute_stockout_brief(
                self.sales,
                self.inventory_d,
                lookback_days=7,
                risk_days=7,
                as_of_date="2026-12-13",
            )
        self.assertIn("No inventory snapshot rows for as-of 2026-12-13", str(ctx.exception))


class ShiftRestockMathTests(unittest.TestCase):
    """Ask Shift restock recommendations must not off-by-one on whole-unit boundaries."""

    def test_exact_whole_unit_boundary(self):
        from app.services.shift.ask import extra_units_for_cover

        # P2 fixture E: 8 sold / 7 days, stock 10 → 14d needs exactly 16 → 6 extra.
        extra, needed = extra_units_for_cover(
            stock_on_hand=10,
            units_sold_in_window=8,
            lookback_days=7,
            target_days=14,
        )
        self.assertEqual(needed, 16.0)
        self.assertEqual(extra, 6)

    def test_fractional_shortfall_rounds_up(self):
        from app.services.shift.ask import extra_units_for_cover

        # 3 sold / 7 days × 14 = 6 exactly? Use 5 sold / 7 × 14 = 10 needed; stock 9.5 → 1 extra.
        # Genuinely fractional: 1 sold / 3 days × 10 = 10/3 ≈ 3.333, stock 3 → 1 extra.
        extra, needed = extra_units_for_cover(
            stock_on_hand=3,
            units_sold_in_window=1,
            lookback_days=3,
            target_days=10,
        )
        self.assertAlmostEqual(needed, 10 / 3, places=9)
        self.assertEqual(extra, 1)

    def test_stock_already_meets_target(self):
        from app.services.shift.ask import extra_units_for_cover

        extra, needed = extra_units_for_cover(
            stock_on_hand=20,
            units_sold_in_window=8,
            lookback_days=7,
            target_days=14,
        )
        self.assertEqual(needed, 16.0)
        self.assertEqual(extra, 0)

    def test_rounded_rate_alone_would_off_by_one_but_window_total_does_not(self):
        from app.services.shift.ask import extra_units_for_cover

        rounded_rate = round(8 / 7, 4)  # 1.1429
        bad = max(0, __import__("math").ceil(14 * rounded_rate - 10))
        self.assertEqual(bad, 7)
        extra, _ = extra_units_for_cover(
            stock_on_hand=10,
            units_sold_in_window=8,
            lookback_days=7,
            target_days=14,
        )
        self.assertEqual(extra, 6)


class ShiftPathTests(unittest.TestCase):
    def test_rejects_foreign_upload_path(self):
        with self.assertRaises(UserPathError) as ctx:
            resolve_user_upload(1, "uploads/user_2/secret.csv", must_exist=False)
        self.assertEqual(ctx.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
