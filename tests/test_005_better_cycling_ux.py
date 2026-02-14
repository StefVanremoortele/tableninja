from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

from window_cycler import WindowCycler
from window_finder import PokerWindow


class BetterCyclingUXTests(TestCase):
    def _build_windows(self) -> list[PokerWindow]:
        return [
            PokerWindow(hwnd=1, title="Table A", platform="pokerstars"),
            PokerWindow(hwnd=2, title="Table B", platform="ggpoker"),
            PokerWindow(hwnd=3, title="Table C", platform="pokerstars"),
        ]

    def test_no_wrap_stops_at_end(self) -> None:
        cycler = WindowCycler(
            {"pokerstars": {"enabled": True}, "ggpoker": {"enabled": True}},
            {"wrap": False, "skip_minimized": False, "scope": "all"},
        )

        with (
            patch("window_cycler.find_poker_tables", return_value=self._build_windows()),
            patch.object(cycler, "_activate_current") as activate_mock,
            patch.object(cycler, "_print") as print_mock,
        ):
            cycler.cycle_next()  # idx 0
            cycler.cycle_next()  # idx 1
            cycler.cycle_next()  # idx 2
            cycler.cycle_next()  # should stop at end

        self.assertEqual(activate_mock.call_count, 3)
        self.assertEqual(cycler._index, 2)
        print_mock.assert_called_with("Reached last table (wrap disabled).")

    def test_skip_minimized_filters_windows(self) -> None:
        cycler = WindowCycler(
            {"pokerstars": {"enabled": True}, "ggpoker": {"enabled": True}},
            {"wrap": True, "skip_minimized": True, "scope": "all"},
        )

        with (
            patch("window_cycler.find_poker_tables", return_value=self._build_windows()),
            patch("window_cycler.user32.IsIconic", side_effect=lambda hwnd: hwnd == 2),
            patch.object(cycler, "_activate_current") as activate_mock,
        ):
            cycler.cycle_next()

        self.assertEqual([w.hwnd for w in cycler._windows], [1, 3])
        self.assertEqual(cycler._index, 0)
        self.assertEqual(activate_mock.call_count, 1)

    def test_platform_scope_filters_by_layout_platform_filter(self) -> None:
        cycler = WindowCycler(
            {"pokerstars": {"enabled": True}, "ggpoker": {"enabled": True}},
            {"wrap": True, "skip_minimized": False, "scope": "platform"},
            layout_commands_config={"platform_filter": ["pokerstars"]},
        )

        with (
            patch("window_cycler.find_poker_tables", return_value=self._build_windows()),
            patch.object(cycler, "_activate_current") as activate_mock,
        ):
            cycler.cycle_next()

        self.assertEqual([w.platform for w in cycler._windows], ["pokerstars", "pokerstars"])
        self.assertEqual(activate_mock.call_count, 1)

    def test_current_monitor_scope_filters_windows(self) -> None:
        cycler = WindowCycler(
            {"pokerstars": {"enabled": True}, "ggpoker": {"enabled": True}},
            {"wrap": True, "skip_minimized": False, "scope": "current_monitor"},
        )

        with (
            patch("window_cycler.find_poker_tables", return_value=self._build_windows()),
            patch("window_cycler._get_active_monitor_index", return_value=1),
            patch("window_cycler._monitor_index_for_hwnd", side_effect=lambda hwnd: 1 if hwnd in (2, 3) else 0),
            patch.object(cycler, "_activate_current") as activate_mock,
        ):
            cycler.cycle_next()

        self.assertEqual([w.hwnd for w in cycler._windows], [2, 3])
        self.assertEqual(activate_mock.call_count, 1)

    def test_feedback_contains_platform_and_scope(self) -> None:
        cycler = WindowCycler(
            {"pokerstars": {"enabled": True}},
            {"wrap": True, "skip_minimized": False, "scope": "platform"},
            layout_commands_config={"platform_filter": ["pokerstars"]},
        )
        cycler._windows = [PokerWindow(hwnd=1, title="Table A", platform="pokerstars")]
        cycler._index = 0

        with (
            patch.object(cycler, "_print") as print_mock,
            patch("window_cycler.user32.IsIconic", return_value=False),
            patch("window_cycler._force_foreground"),
            patch("window_cycler.user32.GetWindowRect", return_value=False),
        ):
            cycler._activate_current()

        print_mock.assert_called_with("[1/1] [pokerstars] [scope:platform] Table A")
