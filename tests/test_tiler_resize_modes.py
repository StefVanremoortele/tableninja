from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

from monitor_info import MonitorWorkArea
from tiler import compute_placements
from window_finder import PokerWindow


class TilerResizeModeTests(TestCase):
    def setUp(self) -> None:
        self.monitors = [
            MonitorWorkArea(x=0, y=0, width=1000, height=500, is_primary=True),
        ]
        self.windows = [
            PokerWindow(hwnd=11, title="Table 1", platform="pokerstars"),
            PokerWindow(hwnd=22, title="Table 2", platform="pokerstars"),
        ]

    def test_resize_fill_keeps_existing_cell_fill_behavior(self) -> None:
        placements = compute_placements(
            self.windows,
            self.monitors,
            {
                "monitor_indices": [0],
                "padding": 0,
                "gap": 0,
                "distribution": "fill_first",
                "resize_mode": "resize_fill",
                "per_monitor": {"cols": 2, "rows": 1},
                "window_size": None,
            },
        )

        self.assertEqual(len(placements), 2)
        self.assertEqual((placements[0].x, placements[0].y, placements[0].width, placements[0].height), (0, 0, 500, 500))
        self.assertEqual((placements[1].x, placements[1].y, placements[1].width, placements[1].height), (500, 0, 500, 500))

    def test_move_only_preserves_window_size_and_clamps_position(self) -> None:
        with patch("tiler._get_window_size", return_value=(700, 300)):
            placements = compute_placements(
                self.windows,
                self.monitors,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "resize_mode": "move_only",
                    "per_monitor": {"cols": 2, "rows": 1},
                    "window_size": None,
                },
            )

        self.assertEqual(len(placements), 2)
        self.assertEqual((placements[0].x, placements[0].y, placements[0].width, placements[0].height), (0, 0, 700, 300))
        self.assertEqual((placements[1].x, placements[1].y, placements[1].width, placements[1].height), (300, 0, 700, 300))

    def test_ratio_fit_preserves_aspect_ratio_within_cell(self) -> None:
        with patch("tiler._get_window_size", return_value=(800, 400)):
            placements = compute_placements(
                [self.windows[0]],
                self.monitors,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "resize_mode": "ratio_fit",
                    "per_monitor": {"cols": 2, "rows": 1},
                    "window_size": None,
                },
            )

        self.assertEqual(len(placements), 1)
        p = placements[0]
        self.assertEqual((p.width, p.height), (500, 250))
        self.assertEqual((p.x, p.y), (0, 125))

    def test_ratio_fit_falls_back_to_resize_fill_when_source_size_missing(self) -> None:
        with patch("tiler._get_window_size", return_value=None):
            placements = compute_placements(
                [self.windows[0]],
                self.monitors,
                {
                    "monitor_indices": [0],
                    "padding": 0,
                    "gap": 0,
                    "distribution": "fill_first",
                    "resize_mode": "ratio_fit",
                    "per_monitor": {"cols": 2, "rows": 1},
                    "window_size": None,
                },
            )

        self.assertEqual(len(placements), 1)
        self.assertEqual((placements[0].width, placements[0].height), (500, 500))
