from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

import main
from window_finder import PokerWindow


class _CyclerStub:
    def __init__(self) -> None:
        self.dismiss_count = 0

    def dismiss(self) -> None:
        self.dismiss_count += 1


class WindowStateCommandTests(TestCase):
    def test_minimize_all_tables_calls_showwindow_for_each_table(self) -> None:
        config_holder = [{"platforms": {"pokerstars": {"enabled": True}}}]
        tables = [
            PokerWindow(hwnd=101, title="A", platform="pokerstars"),
            PokerWindow(hwnd=202, title="B", platform="pokerstars"),
        ]
        cycler = _CyclerStub()

        with (
            patch("main.find_poker_tables", return_value=tables),
            patch("main.user32.ShowWindow") as show_window,
        ):
            main.minimize_all_tables(config_holder, cycler)

        self.assertEqual(cycler.dismiss_count, 1)
        self.assertEqual(show_window.call_count, 2)
        self.assertEqual(show_window.call_args_list[0].args[0], 101)
        self.assertEqual(show_window.call_args_list[0].args[1], main.SW_MINIMIZE)
        self.assertEqual(show_window.call_args_list[1].args[0], 202)
        self.assertEqual(show_window.call_args_list[1].args[1], main.SW_MINIMIZE)

    def test_restore_all_tables_calls_showwindow_for_each_table(self) -> None:
        config_holder = [{"platforms": {"ggpoker": {"enabled": True}}}]
        tables = [
            PokerWindow(hwnd=9, title="A", platform="ggpoker"),
            PokerWindow(hwnd=10, title="B", platform="ggpoker"),
        ]
        cycler = _CyclerStub()

        with (
            patch("main.find_poker_tables", return_value=tables),
            patch("main.user32.ShowWindow") as show_window,
        ):
            main.restore_all_tables(config_holder, cycler)

        self.assertEqual(cycler.dismiss_count, 1)
        self.assertEqual(show_window.call_count, 2)
        self.assertEqual(show_window.call_args_list[0].args[0], 9)
        self.assertEqual(show_window.call_args_list[0].args[1], main.SW_RESTORE)
        self.assertEqual(show_window.call_args_list[1].args[0], 10)
        self.assertEqual(show_window.call_args_list[1].args[1], main.SW_RESTORE)

    def test_maximize_active_table_only_for_poker_window(self) -> None:
        config_holder = [{"platforms": {"unibet": {"enabled": True}}}]
        cycler = _CyclerStub()

        with (
            patch("main.user32.GetForegroundWindow", return_value=555),
            patch("main.is_poker_window", return_value=True),
            patch("main.user32.ShowWindow") as show_window,
        ):
            main.maximize_active_table(config_holder, cycler)

        self.assertEqual(cycler.dismiss_count, 1)
        show_window.assert_called_once()
        self.assertEqual(show_window.call_args.args[0], 555)
        self.assertEqual(show_window.call_args.args[1], main.SW_MAXIMIZE)

    def test_maximize_active_table_ignores_non_poker_window(self) -> None:
        config_holder = [{"platforms": {"unibet": {"enabled": True}}}]
        cycler = _CyclerStub()

        with (
            patch("main.user32.GetForegroundWindow", return_value=777),
            patch("main.is_poker_window", return_value=False),
            patch("main.user32.ShowWindow") as show_window,
        ):
            main.maximize_active_table(config_holder, cycler)

        self.assertEqual(cycler.dismiss_count, 1)
        show_window.assert_not_called()
