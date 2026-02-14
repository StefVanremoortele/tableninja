from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

from monitor_info import MonitorWorkArea
from tiler import compute_placements
from window_finder import PokerWindow


class TilerAutoLayoutTests(TestCase):
    def setUp(self) -> None:
        self.monitors = [
            MonitorWorkArea(x=0, y=0, width=1920, height=1080, is_primary=True),
            MonitorWorkArea(x=1920, y=0, width=1200, height=900, is_primary=False),
        ]

    def test_auto_layout_computes_per_monitor_grids_independently(self) -> None:
        windows = [
            PokerWindow(hwnd=1, title="A", platform="p0"),
            PokerWindow(hwnd=2, title="B", platform="p0"),
            PokerWindow(hwnd=3, title="C", platform="p0"),
            PokerWindow(hwnd=4, title="D", platform="p1"),
        ]
        platforms = {
            "p0": {"monitor": 0},
            "p1": {"monitor": 1},
        }

        with patch("tiler._get_window_size", return_value=(1600, 900)):
            placements = compute_placements(
                windows,
                self.monitors,
                {
                    "monitor_indices": [0, 1],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "balanced",
                    "layout_mode": "auto_per_monitor",
                    "auto_window_size_policy": "ignore_fixed_size",
                    "resize_mode": "resize_fill",
                    "per_monitor": {"cols": 1, "rows": 1},
                    "window_size": None,
                },
                platforms=platforms,
            )

        self.assertEqual(len(placements), 4)
        # Monitor 0 has 3 windows and should become a multi-row grid.
        self.assertTrue(any(p.hwnd == 3 and p.y > 0 for p in placements))
        # Monitor 1 has 1 window and should fill that monitor's area.
        single = next(p for p in placements if p.hwnd == 4)
        self.assertEqual((single.x, single.y, single.width, single.height), (1920, 0, 1200, 900))

    def test_auto_layout_balanced_fit_prefers_2x2_for_three_windows(self) -> None:
        monitor = [MonitorWorkArea(x=0, y=0, width=1920, height=1080, is_primary=True)]
        windows = [
            PokerWindow(hwnd=11, title="A", platform="p"),
            PokerWindow(hwnd=22, title="B", platform="p"),
            PokerWindow(hwnd=33, title="C", platform="p"),
        ]

        with patch("tiler._get_window_size", return_value=(1600, 900)):
            placements = compute_placements(
                windows,
                monitor,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "layout_mode": "auto_per_monitor",
                    "auto_window_size_policy": "ignore_fixed_size",
                    "resize_mode": "resize_fill",
                    "per_monitor": {"cols": 1, "rows": 1},
                    "window_size": None,
                },
            )

        self.assertEqual(len(placements), 3)
        # In a 2x2 choice, third window starts a second row.
        self.assertGreater(placements[2].y, 0)

    def test_auto_policy_ignore_fixed_size_ignores_window_size(self) -> None:
        monitor = [MonitorWorkArea(x=0, y=0, width=1000, height=500, is_primary=True)]
        windows = [
            PokerWindow(hwnd=1, title="A", platform="p"),
            PokerWindow(hwnd=2, title="B", platform="p"),
        ]

        with patch("tiler._get_window_size", return_value=(1600, 900)):
            placements = compute_placements(
                windows,
                monitor,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "layout_mode": "auto_per_monitor",
                    "auto_window_size_policy": "ignore_fixed_size",
                    "resize_mode": "resize_fill",
                    "per_monitor": {"cols": 1, "rows": 1},
                    "window_size": {"width": 700, "height": 400},
                },
            )

        self.assertEqual((placements[0].width, placements[0].height), (500, 500))

    def test_auto_policy_honor_fixed_size_preserves_window_size(self) -> None:
        monitor = [MonitorWorkArea(x=0, y=0, width=1000, height=500, is_primary=True)]
        windows = [
            PokerWindow(hwnd=1, title="A", platform="p"),
            PokerWindow(hwnd=2, title="B", platform="p"),
        ]

        with patch("tiler._get_window_size", return_value=(1600, 900)):
            placements = compute_placements(
                windows,
                monitor,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "layout_mode": "auto_per_monitor",
                    "auto_window_size_policy": "honor_fixed_size",
                    "resize_mode": "resize_fill",
                    "per_monitor": {"cols": 1, "rows": 1},
                    "window_size": {"width": 700, "height": 400},
                },
            )

        self.assertEqual((placements[0].width, placements[0].height), (700, 400))

    def test_auto_policy_disable_auto_if_set_uses_fixed_per_monitor_grid(self) -> None:
        monitor = [MonitorWorkArea(x=0, y=0, width=1000, height=500, is_primary=True)]
        windows = [
            PokerWindow(hwnd=1, title="A", platform="p"),
            PokerWindow(hwnd=2, title="B", platform="p"),
        ]

        with patch("tiler._get_window_size", return_value=(1600, 900)):
            placements = compute_placements(
                windows,
                monitor,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "layout_mode": "auto_per_monitor",
                    "auto_window_size_policy": "disable_auto_if_set",
                    "resize_mode": "resize_fill",
                    "per_monitor": {"cols": 1, "rows": 2},
                    "window_size": {"width": 700, "height": 400},
                },
            )

        self.assertEqual(len(placements), 2)
        self.assertEqual((placements[0].x, placements[0].y), (0, 0))
        self.assertEqual((placements[1].x, placements[1].y), (0, 250))

    def test_auto_layout_fallback_target_aspect_when_window_sizes_unavailable(self) -> None:
        monitor = [MonitorWorkArea(x=0, y=0, width=1600, height=900, is_primary=True)]
        windows = [
            PokerWindow(hwnd=1, title="A", platform="p"),
            PokerWindow(hwnd=2, title="B", platform="p"),
            PokerWindow(hwnd=3, title="C", platform="p"),
        ]

        with patch("tiler._get_window_size", return_value=None):
            placements = compute_placements(
                windows,
                monitor,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "layout_mode": "auto_per_monitor",
                    "auto_window_size_policy": "ignore_fixed_size",
                    "resize_mode": "resize_fill",
                    "per_monitor": {"cols": 1, "rows": 1},
                    "window_size": None,
                },
            )

        self.assertEqual(len(placements), 3)
        self.assertTrue(all(p.width > 0 and p.height > 0 for p in placements))
