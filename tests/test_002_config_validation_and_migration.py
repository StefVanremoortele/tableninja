from __future__ import annotations

import json
from pathlib import Path
from unittest import TestCase

from config_manager import (
    ConfigValidationError,
    CURRENT_CONFIG_VERSION,
    load_config_file,
    prepare_config,
)

FIXTURES = Path("tests/fixtures")


class ConfigValidationAndMigrationTests(TestCase):
    def test_prepare_config_accepts_valid_fixture(self) -> None:
        raw = json.loads((FIXTURES / "config_valid.json").read_text(encoding="utf-8-sig"))
        config, changed, notes = prepare_config(raw)

        self.assertEqual(config["config_version"], CURRENT_CONFIG_VERSION)
        self.assertEqual(config["hotkey"], config["hotkey_tile_all"])
        self.assertFalse(notes)
        self.assertIsInstance(changed, bool)

    def test_prepare_config_migrates_legacy_v1_fixture(self) -> None:
        raw = json.loads((FIXTURES / "config_legacy_v1.json").read_text(encoding="utf-8-sig"))
        config, changed, notes = prepare_config(raw)

        self.assertTrue(changed)
        self.assertEqual(config["config_version"], CURRENT_CONFIG_VERSION)
        self.assertIn("hotkey_tile_all", config)
        self.assertIn("hotkey_tile_active_monitor", config)
        self.assertIn("hotkey_tile_platform", config)
        self.assertIn("hotkey_minimize_all", config)
        self.assertIn("hotkey_restore_all", config)
        self.assertIn("hotkey_maximize_active", config)
        self.assertIn("layout_commands", config)
        self.assertIn("platform_filter", config["layout_commands"])
        self.assertEqual(config["grid"]["layout_mode"], "fixed")
        self.assertEqual(config["grid"]["auto_window_size_policy"], "ignore_fixed_size")
        self.assertEqual(config["grid"]["resize_mode"], "resize_fill")
        self.assertTrue(any("Migrated config" in n for n in notes))

    def test_prepare_config_rejects_invalid_fixture_with_clear_errors(self) -> None:
        raw = json.loads((FIXTURES / "config_invalid.json").read_text(encoding="utf-8-sig"))

        with self.assertRaises(ConfigValidationError) as ctx:
            prepare_config(raw)

        joined = "\n".join(ctx.exception.errors)
        self.assertIn("platform 'pokerstars' detection", joined)
        self.assertIn("grid.distribution", joined)
        self.assertIn("cycling.highlight_color", joined)

    def test_load_config_file_raises_for_missing_file(self) -> None:
        with self.assertRaises(ConfigValidationError) as ctx:
            load_config_file("tests/fixtures/does_not_exist.json")

        self.assertIn("Config file not found", "\n".join(ctx.exception.errors))

    def test_prepare_config_rejects_invalid_cycling_scope_settings(self) -> None:
        raw = json.loads((FIXTURES / "config_valid.json").read_text(encoding="utf-8-sig"))
        raw["cycling"]["scope"] = "invalid_scope"
        raw["cycling"]["wrap"] = "yes"
        raw["cycling"]["skip_minimized"] = "no"

        with self.assertRaises(ConfigValidationError) as ctx:
            prepare_config(raw)

        joined = "\n".join(ctx.exception.errors)
        self.assertIn("cycling.scope", joined)
        self.assertIn("cycling.wrap", joined)
        self.assertIn("cycling.skip_minimized", joined)

    def test_prepare_config_rejects_invalid_focus_guard_fields(self) -> None:
        raw = json.loads((FIXTURES / "config_valid.json").read_text(encoding="utf-8-sig"))
        raw["tracking"]["focus_guard_mode"] = "aggressive"
        raw["tracking"]["focus_allowlist"] = [""]

        with self.assertRaises(ConfigValidationError) as ctx:
            prepare_config(raw)

        joined = "\n".join(ctx.exception.errors)
        self.assertIn("tracking.focus_guard_mode", joined)
        self.assertIn("tracking.focus_allowlist", joined)

    def test_prepare_config_rejects_invalid_resize_mode_and_new_hotkeys(self) -> None:
        raw = json.loads((FIXTURES / "config_valid.json").read_text(encoding="utf-8-sig"))
        raw["grid"]["layout_mode"] = "smartest"
        raw["grid"]["auto_window_size_policy"] = "sometimes"
        raw["grid"]["resize_mode"] = "stretch_everything"
        raw["hotkey_minimize_all"] = ""
        raw["hotkey_restore_all"] = "ctrl+shift+"
        raw["hotkey_maximize_active"] = "this-is-not-a-hotkey"

        with self.assertRaises(ConfigValidationError) as ctx:
            prepare_config(raw)

        joined = "\n".join(ctx.exception.errors)
        self.assertIn("grid.layout_mode", joined)
        self.assertIn("grid.auto_window_size_policy", joined)
        self.assertIn("grid.resize_mode", joined)
        self.assertIn("hotkey_minimize_all", joined)
        self.assertIn("hotkey_restore_all", joined)
        self.assertIn("hotkey_maximize_active", joined)
