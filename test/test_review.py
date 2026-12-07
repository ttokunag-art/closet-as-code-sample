"""日付と通知の境界を固定したテスト。"""

import unittest
import warnings
from datetime import date
from pathlib import Path

import yaml

from scripts.retirement_report import (
    collect_upcoming_retirements,
    format_markdown_report,
    parse_retirement_date,
)
from scripts.review_rules import warn_stale_inventory

ROOT = Path(__file__).resolve().parents[1]


class ReviewTests(unittest.TestCase):
    def test_retirement_dates_use_the_end_of_the_month_or_year(self):
        self.assertEqual(parse_retirement_date(2025), date(2025, 12, 31))
        self.assertEqual(parse_retirement_date("2024年2月"), date(2024, 2, 29))
        for value in ("2025年13月", "来年", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_retirement_date(value)

    def test_report_includes_overdue_and_within_window(self):
        closet = yaml.safe_load((ROOT / "closet.yaml").read_text(encoding="utf-8"))
        today = date(2025, 12, 1)
        due = collect_upcoming_retirements(closet, today, 90)
        self.assertEqual([item["id"] for item in due], ["a01", "a02"])
        report = format_markdown_report(due, today, 90)
        for text in ("期限超過（1日）", "残り30日", "2件"):
            self.assertIn(text, report)

    def test_retirement_window_includes_day_90(self):
        closet = {"items": {"tops": [
            {"id": "d01", "name": "シャツ", "retirement_year": "2025年3月"},
        ]}}
        today = date(2024, 12, 31)
        self.assertEqual(collect_upcoming_retirements(closet, today, 89), [])
        due = collect_upcoming_retirements(closet, today, 90)
        self.assertEqual(due[0]["days_remaining"], 90)

    def test_inventory_warns_after_day_30(self):
        item = {"id": "w01", "tier": "一軍", "availability": {"checked_at": "2025-11-20"}}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            warn_stale_inventory([item], date(2025, 12, 20), 30)
        self.assertEqual(caught, [])
        with self.assertWarnsRegex(UserWarning, "31日"):
            warn_stale_inventory([item], date(2025, 12, 21), 30)

    def test_inventory_hold_expires_on_the_specified_day(self):
        item = {"id": "w01", "tier": "一軍", "availability": {
            "checked_at": "2025-11-20",
            "hold_until": "2026-01-05",
            "hold_reason": "新色の発売待ち",
        }}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            warn_stale_inventory([item], date(2026, 1, 4), 30)
        self.assertEqual(caught, [])
        with self.assertWarns(UserWarning):
            warn_stale_inventory([item], date(2026, 1, 5), 30)
