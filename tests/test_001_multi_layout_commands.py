from __future__ import annotations

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import main
from monitor_info import MonitorWorkArea
from window_finder import PokerWindow


class _CyclerStub:
    def __init__(self) -> None:
        self.dismiss_called = False
        self.order: list[int] = []

    def dismiss(self) -> None:
        self.dismiss_called = True

    def set_tile_order(self, hwnd_order: list[int]) -> None:
        self.order = hwnd_order


class MultiLayoutCommandTests(TestCase):
    def test_resolve_tile_hotkeys_uses_legacy_alias(self) -> None:
        hotkeys = main._resolve_tile_hotkeys({"hotkey": "ctrl+alt+t"})
        self.assertEqual(hotkeys["tile_all"], "ctrl+alt+t")
        self.assertEqual(hotkeys["tile_active_monitor"], "ctrl+shift+a")
        self.assertEqual(hotkeys["tile_platform"], "ctrl+shift+p")

    def test_resolve_platform_filter_defaults_to_all_platforms(self) -> None:
        cfg = {"layout_commands": {"platform_filter": []}}
        platforms = {"pokerstars": {}, "ggpoker": {}, "unibet": {}}
        self.assertEqual(
            main._resolve_platform_filter(cfg, platforms),
            ["pokerstars", "ggpoker", "unibet"],
        )

    def test_tile_tables_platform_mode_filters_tables(self) -> None:
        config_holder = [
            {
                "platforms": {"pokerstars": {"enabled": True}, "ggpoker": {"enabled": True}},
                "layout_commands": {"platform_filter": ["pokerstars"]},
                "grid": {"monitor_indices": [0]},
            }
        ]
        tables = [
            PokerWindow(hwnd=1, title="PS Table", platform="pokerstars"),
            PokerWindow(hwnd=2, title="GG Table", platform="ggpoker"),
        ]
        monitors = [MonitorWorkArea(x=0, y=0, width=1920, height=1080, is_primary=True)]
        cycler = _CyclerStub()

        def _fake_compute(windows, _monitors, _grid, platforms=None):
            _ = platforms
            return [SimpleNamespace(hwnd=w.hwnd) for w in windows]

        with (
            patch("main.find_poker_tables", return_value=tables),
            patch("main.get_monitors", return_value=monitors),
            patch("main.compute_placements", side_effect=_fake_compute) as compute_mock,
            patch("main.apply_placements"),
        ):
            main.tile_tables(config_holder, cycler, mode="platform")

        compute_args, compute_kwargs = compute_mock.call_args
        self.assertEqual([w.hwnd for w in compute_args[0]], [1])
        self.assertEqual(compute_kwargs["platforms"], config_holder[0]["platforms"])
        self.assertEqual(cycler.order, [1])

    def test_tile_tables_active_monitor_mode_filters_and_overrides_monitor_indices(self) -> None:
        config_holder = [
            {
                "platforms": {"pokerstars": {"enabled": True}, "ggpoker": {"enabled": True}},
                "grid": {"monitor_indices": [0, 1]},
            }
        ]
        tables = [
            PokerWindow(hwnd=101, title="Table A", platform="pokerstars"),
            PokerWindow(hwnd=202, title="Table B", platform="ggpoker"),
        ]
        monitors = [
            MonitorWorkArea(x=0, y=0, width=1280, height=1024, is_primary=True),
            MonitorWorkArea(x=1280, y=0, width=1280, height=1024, is_primary=False),
        ]
        cycler = _CyclerStub()

        def _fake_compute(windows, _monitors, grid_cfg, platforms=None):
            _ = platforms
            # The active monitor mode should force a single monitor index.
            assert grid_cfg["monitor_indices"] == [1]
            return [SimpleNamespace(hwnd=w.hwnd) for w in windows]

        with (
            patch("main.find_poker_tables", return_value=tables),
            patch("main.get_monitors", return_value=monitors),
            patch("main._get_active_monitor_index", return_value=1),
            patch(
                "main._monitor_index_for_hwnd",
                side_effect=lambda hwnd, _mons: 1 if hwnd == 202 else 0,
            ),
            patch("main.compute_placements", side_effect=_fake_compute) as compute_mock,
            patch("main.apply_placements"),
        ):
            main.tile_tables(config_holder, cycler, mode="active_monitor")

        compute_args, _ = compute_mock.call_args
        self.assertEqual([w.hwnd for w in compute_args[0]], [202])
        self.assertEqual(cycler.order, [202])
