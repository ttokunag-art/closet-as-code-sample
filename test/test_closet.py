"""台帳の構造と購入候補の状態を検証する。"""

import re
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from scripts.retirement_report import parse_retirement_date
from scripts.review_rules import capacity_items, warn_stale_inventory

ROOT = Path(__file__).resolve().parents[1]


def load_yaml(filename):
    return yaml.safe_load((ROOT / filename).read_text(encoding="utf-8"))


def entries(section):
    return [item for group in section.values() for item in group]


class ClosetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.closet = load_yaml("closet.yaml")
        cls.brands = load_yaml("brands.yaml")["brands"]

    def test_sections_have_expected_shape(self):
        self.assertIsInstance(self.closet["_instructions"]["data_interpretation"], dict)
        self.assertIsInstance(self.closet["profile"], dict)
        for key in ("items", "wishlist"):
            self.assertIsInstance(self.closet[key], dict)
            for group in self.closet[key].values():
                self.assertIsInstance(group, list)
                for item in group:
                    for field in ("id", "name", "brand"):
                        self.assertIsInstance(item[field], str)
                        self.assertTrue(item[field].strip())

    def test_ids_are_unique_across_items_and_wishlist(self):
        items = entries(self.closet["items"]) + entries(self.closet["wishlist"])
        ids = [item["id"] for item in items]
        self.assertEqual(len(ids), len(set(ids)), "IDが重複しています")
        for item_id in ids:
            self.assertRegex(item_id, r"\A[a-z0-9]{3}\Z")

    def test_brand_names_use_canonical_spellings(self):
        known_names = {brand["name"] for brand in self.brands}
        self.assertEqual(len(self.brands), len(known_names))
        items = entries(self.closet["items"]) + entries(self.closet["wishlist"])
        for item in items:
            with self.subTest(item=item["id"]):
                name = item["brand"]
                suggested = [
                    brand["name"]
                    for brand in self.brands
                    if any(re.fullmatch(pattern, name, re.I) for pattern in brand["patterns"])
                ]
                self.assertIn(name, known_names, f"未登録のブランド表記 {name!r}。候補 {suggested}")

    def test_retirement_dates_and_exemptions(self):
        for item in entries(self.closet["items"]):
            with self.subTest(item=item["id"]):
                value = item["retirement_year"]
                if item.get("retirement_exempt"):
                    self.assertIsNone(value)
                else:
                    self.assertIsInstance(parse_retirement_date(value), date)

    def test_first_tier_records_have_inventory_evidence(self):
        for item in entries(self.closet["wishlist"]):
            with self.subTest(item=item["id"]):
                self.assertIn(item["tier"], {"一軍", "二軍"})
                date.fromisoformat(str(item["reviewed_at"]))
                if item["tier"] == "一軍":
                    availability = item["availability"]
                    self.assertEqual(availability["status"], "在庫確認済み")
                    date.fromisoformat(str(availability["checked_at"]))
                    sources = availability["sources"]
                    self.assertIsInstance(sources, list)
                    self.assertTrue(sources)
                    for source in sources:
                        url = urlsplit(source)
                        self.assertEqual(url.scheme, "https")
                        self.assertTrue(url.hostname)

    def test_inventory_freshness_is_a_review_warning(self):
        days = self.closet["profile"]["wishlist_policy"]["first_tier_inventory_valid_days"]
        warn_stale_inventory(entries(self.closet["wishlist"]), date.today(), days)

    def test_summer_bottoms_capacity_counts_main_items(self):
        summer_bottoms = [
            item for item in self.closet["items"].get("bottoms", [])
            if "夏" in item.get("season", [])
        ]
        for item in summer_bottoms:
            self.assertIn(item.get("capacity_role"), {None, "main", "home", "auxiliary"})
        limit = self.closet["profile"]["closet_capacity_policy"]["bottoms"]["summer_main_max"]
        self.assertLessEqual(len(capacity_items(summer_bottoms)), limit)
