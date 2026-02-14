from __future__ import annotations

from pathlib import Path
from unittest import TestCase

from tests.test_helpers import load_json_fixture
from window_finder import _matches_any_enabled_platform, _matches_platform


FIXTURE_PATH = Path("tests/fixtures/detection_rule_cases.json")


class DetectionRuleHarnessTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = load_json_fixture(FIXTURE_PATH)
        cls.platforms = cls.fixture["platforms"]

    def test_table_driven_platform_match_cases(self) -> None:
        for case in self.fixture["cases"]:
            with self.subTest(case_id=case["id"]):
                platform_cfg = self.platforms[case["platform"]]
                matched = _matches_platform(case["title"], case["class_name"], platform_cfg)
                self.assertEqual(matched, case["expected"])

    def test_false_positive_regression_cases(self) -> None:
        for case in self.fixture["false_positives"]:
            with self.subTest(case_id=case["id"]):
                matched = _matches_any_enabled_platform(
                    case["title"],
                    case["class_name"],
                    self.platforms,
                )
                self.assertEqual(matched, case["expected"])

    def test_disabled_platform_is_ignored(self) -> None:
        platforms = {
            "pokerstars": {
                **self.platforms["pokerstars"],
                "enabled": False,
            }
        }

        matched = _matches_any_enabled_platform(
            "Table Orion - NL Hold'em",
            "PokerStarsTableFrameClass",
            platforms,
        )

        self.assertFalse(matched)

    def test_keyword_without_pattern_can_match_when_allowed(self) -> None:
        cfg = {
            "enabled": True,
            "detection": {
                "title_pattern": None,
                "title_contains_any": ["Hold'em", "Omaha"],
                "exclude_titles": ["Lobby"],
            },
        }

        self.assertTrue(
            _matches_platform("Fast Hold'em Table", "AnyClass", cfg)
        )
        self.assertFalse(
            _matches_platform("Main Lobby", "AnyClass", cfg)
        )
