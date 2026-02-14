from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

from active_tracker import ActiveWindowTracker


class _OverlayStub:
    def __init__(self) -> None:
        self.shown: list[int] = []
        self.hidden = 0

    def show(self, hwnd: int, color, thickness: int, auto_ms: int) -> None:
        _ = (color, thickness, auto_ms)
        self.shown.append(hwnd)

    def hide(self) -> None:
        self.hidden += 1


class FocusGuardPolicyTests(TestCase):
    def _tracker(self, mode: str = "strict", allowlist: list[str] | None = None) -> ActiveWindowTracker:
        tracker = ActiveWindowTracker(
            {"pokerstars": {"enabled": True}},
            (255, 165, 0),
            4,
            tracking_config={
                "focus_guard_mode": mode,
                "focus_allowlist": allowlist or [],
            },
        )
        tracker._overlay = _OverlayStub()  # type: ignore[attr-defined]
        return tracker

    def test_strict_mode_blocks_programmatic_non_poker_focus(self) -> None:
        tracker = self._tracker("strict")
        tracker.lock_focus(111)

        with (
            patch("active_tracker.is_poker_window", return_value=False),
            patch("active_tracker._is_user_input_active", return_value=False),
            patch("active_tracker.user32.IsWindow", return_value=True),
            patch("active_tracker._window_context", return_value={"title": "notif", "class": "x", "process": "y"}),
            patch("active_tracker._force_foreground") as refocus_mock,
        ):
            tracker._on_foreground_change(0, 0, 222, 0, 0, 0, 0)

        refocus_mock.assert_called_once_with(111)
        self.assertTrue(tracker._focus_locked)
        self.assertEqual(tracker._locked_hwnd, 111)

    def test_normal_mode_allows_programmatic_non_poker_focus(self) -> None:
        tracker = self._tracker("normal")
        tracker.lock_focus(111)

        with (
            patch("active_tracker.is_poker_window", return_value=False),
            patch("active_tracker._is_user_input_active", return_value=False),
            patch("active_tracker.user32.IsWindow", return_value=True),
            patch("active_tracker._window_context", return_value={"title": "notif", "class": "x", "process": "y"}),
            patch("active_tracker._force_foreground") as refocus_mock,
        ):
            tracker._on_foreground_change(0, 0, 222, 0, 0, 0, 0)

        refocus_mock.assert_not_called()
        self.assertFalse(tracker._focus_locked)

    def test_allowlist_bypasses_strict_refocus(self) -> None:
        tracker = self._tracker("strict", allowlist=["title:auth"])
        tracker.lock_focus(111)

        with (
            patch("active_tracker.is_poker_window", return_value=False),
            patch("active_tracker._is_user_input_active", return_value=False),
            patch("active_tracker.user32.IsWindow", return_value=True),
            patch("active_tracker._window_context", return_value={"title": "Auth Prompt", "class": "#32770", "process": "client.exe"}),
            patch("active_tracker._force_foreground") as refocus_mock,
        ):
            tracker._on_foreground_change(0, 0, 222, 0, 0, 0, 0)

        refocus_mock.assert_not_called()
        self.assertFalse(tracker._focus_locked)

    def test_strict_mode_blocks_programmatic_poker_switch(self) -> None:
        tracker = self._tracker("strict")
        tracker.lock_focus(111)

        with (
            patch("active_tracker.is_poker_window", return_value=True),
            patch("active_tracker._is_user_input_active", return_value=False),
            patch("active_tracker._window_context", return_value={"title": "Table", "class": "x", "process": "y"}),
            patch("active_tracker._force_foreground") as refocus_mock,
        ):
            tracker._on_foreground_change(0, 0, 333, 0, 0, 0, 0)

        refocus_mock.assert_called_once_with(111)
        self.assertEqual(tracker._locked_hwnd, 111)

    def test_relaxed_mode_accepts_programmatic_poker_switch(self) -> None:
        tracker = self._tracker("relaxed")
        tracker.lock_focus(111)

        with (
            patch("active_tracker.is_poker_window", return_value=True),
            patch("active_tracker._is_user_input_active", return_value=False),
            patch("active_tracker._window_context", return_value={"title": "Table", "class": "x", "process": "y"}),
            patch("active_tracker._force_foreground") as refocus_mock,
        ):
            tracker._on_foreground_change(0, 0, 333, 0, 0, 0, 0)

        refocus_mock.assert_not_called()
        self.assertEqual(tracker._locked_hwnd, 333)

    def test_allowlist_matching_variants(self) -> None:
        tracker = self._tracker(
            "strict",
            allowlist=["title:auth", "class:#32770", "process:notepad.exe", "generic"],
        )

        with patch(
            "active_tracker._window_context",
            return_value={"title": "Windows Auth", "class": "#32770", "process": "notepad.exe"},
        ):
            self.assertTrue(tracker._is_allowlisted(123))

        with patch(
            "active_tracker._window_context",
            return_value={"title": "Unrelated", "class": "Other", "process": "calc.exe"},
        ):
            self.assertFalse(tracker._is_allowlisted(123))
