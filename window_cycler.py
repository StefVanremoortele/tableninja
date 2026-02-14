from __future__ import annotations

import ctypes
import logging
from datetime import datetime
from typing import TYPE_CHECKING

from ctypes import wintypes

from win32_types import user32, SW_RESTORE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
from window_finder import find_poker_tables, PokerWindow
from logging_setup import log_event, sanitize_window_title

if TYPE_CHECKING:
    from active_tracker import ActiveWindowTracker
logger = logging.getLogger("tableninja.cycler")


class WindowCycler:
    """Cycles through detected poker windows with visual feedback."""

    def __init__(
        self,
        platforms: dict,
        cycling_config: dict,
        tracker: ActiveWindowTracker | None = None,
    ) -> None:
        self._platforms = platforms
        self._tracker = tracker
        self._windows: list[PokerWindow] = []
        self._index: int = -1
        self._tile_order: dict[int, int] = {}

    def update_platforms(self, platforms: dict) -> None:
        self._platforms = platforms

    def cycle_next(self) -> None:
        """Cycle to the next poker window."""
        self._refresh_windows()
        if not self._windows:
            self._print("No poker tables found.")
            return
        self._index = (self._index + 1) % len(self._windows)
        self._activate_current()

    def cycle_prev(self) -> None:
        """Cycle to the previous poker window."""
        self._refresh_windows()
        if not self._windows:
            self._print("No poker tables found.")
            return
        self._index = (self._index - 1) % len(self._windows)
        self._activate_current()

    def set_tile_order(self, hwnd_order: list[int]) -> None:
        """Store visual tile order from the last tiling operation."""
        self._tile_order = {hwnd: idx for idx, hwnd in enumerate(hwnd_order)}

    def dismiss(self) -> None:
        """Reset cycling state. Overlay is managed by the tracker."""
        self._index = -1
        self._windows = []
        self._tile_order = {}
        if self._tracker:
            self._tracker.unlock_focus()

    def _refresh_windows(self) -> None:
        """Re-enumerate poker windows, preserving current selection if possible."""
        old_hwnd = self._windows[self._index].hwnd if 0 <= self._index < len(self._windows) else 0
        self._windows = find_poker_tables(self._platforms)

        # Sort by tile order (visual grid order) when available
        if self._tile_order:
            self._windows.sort(key=lambda w: self._tile_order.get(w.hwnd, float('inf')))

        if not self._windows:
            self._index = -1
            return

        if old_hwnd:
            for i, w in enumerate(self._windows):
                if w.hwnd == old_hwnd:
                    self._index = i
                    return

        # Previous window gone or first cycle — reset to before first
        self._index = -1

    def _activate_current(self) -> None:
        """Focus the current window and show the overlay via tracker."""
        pw = self._windows[self._index]
        pos = f"{self._index + 1}/{len(self._windows)}"
        self._print(f"[{pos}] {pw.title}")

        # Restore if minimized
        if user32.IsIconic(pw.hwnd):
            user32.ShowWindow(pw.hwnd, SW_RESTORE)

        _force_foreground(pw.hwnd)

        # Move cursor to window center and click to activate
        rect = wintypes.RECT()
        if user32.GetWindowRect(pw.hwnd, ctypes.byref(rect)):
            cx = (rect.left + rect.right) // 2
            cy = (rect.top + rect.bottom) // 2
            user32.SetCursorPos(cx, cy)
            user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)

        # Lock focus + show overlay (avoids lag before hook fires)
        if self._tracker:
            self._tracker.lock_focus(pw.hwnd)
            self._tracker.show_for_hwnd(pw.hwnd)

    @staticmethod
    def _print(text: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"  [{ts}] {text}")
        log_event(logger, logging.INFO, "cycler.message", text=sanitize_window_title(text))


def _force_foreground(hwnd: int) -> None:
    """Bring a window to the foreground, bypassing Windows restrictions.

    Windows only allows SetForegroundWindow from the thread that currently
    owns the foreground. We attach our thread's input to the foreground
    window's thread, then call SetForegroundWindow, then detach.
    """
    fg = user32.GetForegroundWindow()
    if fg == hwnd:
        return

    our_tid = ctypes.windll.kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None)

    attached = False
    if our_tid != fg_tid:
        attached = bool(user32.AttachThreadInput(our_tid, fg_tid, True))

    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)

    if attached:
        user32.AttachThreadInput(our_tid, fg_tid, False)
