from __future__ import annotations

import ctypes
import logging
from datetime import datetime
from typing import TYPE_CHECKING

from ctypes import wintypes

from monitor_info import MonitorWorkArea, get_monitors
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
        layout_commands_config: dict | None = None,
    ) -> None:
        self._platforms = platforms
        self._tracker = tracker
        self._windows: list[PokerWindow] = []
        self._index: int = -1
        self._tile_order: dict[int, int] = {}
        self._wrap = True
        self._skip_minimized = False
        self._scope = "all"
        self._scope_platforms: list[str] = []
        self.update_cycling_config(cycling_config, layout_commands_config)

    def update_platforms(self, platforms: dict) -> None:
        self._platforms = platforms

    def update_cycling_config(
        self,
        cycling_config: dict,
        layout_commands_config: dict | None = None,
    ) -> None:
        self._wrap = bool(cycling_config.get("wrap", True))
        self._skip_minimized = bool(cycling_config.get("skip_minimized", False))

        scope = str(cycling_config.get("scope", "all")).strip().lower()
        if scope not in {"all", "platform", "current_monitor"}:
            scope = "all"
        self._scope = scope

        raw_scope_platforms = (layout_commands_config or {}).get("platform_filter", [])
        if isinstance(raw_scope_platforms, list):
            self._scope_platforms = [
                str(p).strip() for p in raw_scope_platforms if str(p).strip()
            ]
        else:
            self._scope_platforms = []

    def cycle_next(self) -> None:
        """Cycle to the next poker window."""
        self._refresh_windows()
        if not self._windows:
            self._print("No poker tables found.")
            return

        if self._index == -1:
            self._index = 0
        elif self._index >= len(self._windows) - 1:
            if not self._wrap:
                self._print("Reached last table (wrap disabled).")
                return
            self._index = 0
        else:
            self._index += 1

        self._activate_current()

    def cycle_prev(self) -> None:
        """Cycle to the previous poker window."""
        self._refresh_windows()
        if not self._windows:
            self._print("No poker tables found.")
            return

        if self._index == -1:
            self._index = len(self._windows) - 1
        elif self._index <= 0:
            if not self._wrap:
                self._print("Reached first table (wrap disabled).")
                return
            self._index = len(self._windows) - 1
        else:
            self._index -= 1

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
        windows = find_poker_tables(self._platforms)

        if self._skip_minimized:
            windows = [w for w in windows if not user32.IsIconic(w.hwnd)]

        if self._scope == "platform":
            allowed = set(self._scope_platforms) if self._scope_platforms else set(self._platforms.keys())
            windows = [w for w in windows if w.platform in allowed]
        elif self._scope == "current_monitor":
            active_monitor = _get_active_monitor_index()
            if active_monitor is None:
                windows = []
            else:
                windows = [w for w in windows if _monitor_index_for_hwnd(w.hwnd) == active_monitor]

        self._windows = windows

        # Sort by tile order (visual grid order) when available
        if self._tile_order:
            self._windows.sort(key=lambda w: self._tile_order.get(w.hwnd, float("inf")))

        if not self._windows:
            self._index = -1
            return

        if old_hwnd:
            for i, w in enumerate(self._windows):
                if w.hwnd == old_hwnd:
                    self._index = i
                    return

        # Previous window gone or first cycle - reset to before first
        self._index = -1

    def _activate_current(self) -> None:
        """Focus the current window and show the overlay via tracker."""
        pw = self._windows[self._index]
        pos = f"{self._index + 1}/{len(self._windows)}"
        self._print(f"[{pos}] [{pw.platform}] [scope:{self._scope}] {pw.title}")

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


def _monitor_index_for_point(x: int, y: int, monitors: list[MonitorWorkArea]) -> int | None:
    for idx, monitor in enumerate(monitors):
        if monitor.x <= x < monitor.right and monitor.y <= y < monitor.bottom:
            return idx
    return None


def _monitor_index_for_hwnd(hwnd: int) -> int | None:
    if not hwnd:
        return None

    monitors = get_monitors()
    if not monitors:
        return None

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None

    center_x = (rect.left + rect.right) // 2
    center_y = (rect.top + rect.bottom) // 2
    return _monitor_index_for_point(center_x, center_y, monitors)


def _get_active_monitor_index() -> int | None:
    fg = user32.GetForegroundWindow()
    return _monitor_index_for_hwnd(fg)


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
