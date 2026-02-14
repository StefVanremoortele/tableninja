from __future__ import annotations

import ctypes
import logging
from typing import Callable

from win32_types import (
    user32,
    WINEVENTPROC,
    EVENT_SYSTEM_FOREGROUND,
    EVENT_SYSTEM_MOVESIZESTART,
    EVENT_SYSTEM_MOVESIZEEND,
    WINEVENT_OUTOFCONTEXT,
    WINEVENT_SKIPOWNPROCESS,
    VK_LBUTTON,
    VK_RBUTTON,
    VK_MBUTTON,
    VK_MENU,
)
from window_finder import is_poker_window
from highlight_overlay import HighlightOverlay
from logging_setup import log_event
logger = logging.getLogger("tableninja.tracker")


def _is_user_input_active() -> bool:
    """Check if the user is physically pressing a mouse button or Alt key.

    Used to distinguish intentional focus switches (click, Alt+Tab) from
    programmatic focus theft (popup dialogs, notifications).
    """
    for vk in (VK_LBUTTON, VK_RBUTTON, VK_MBUTTON, VK_MENU):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            return True
    return False


def _force_foreground(hwnd: int) -> None:
    """Re-focus a window, using AttachThreadInput to bypass restrictions."""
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


class ActiveWindowTracker:
    """Shows/hides a highlight overlay whenever a poker window gains focus.

    Uses a WinEventHook (EVENT_SYSTEM_FOREGROUND) installed on the
    message-pumping thread for instant, zero-polling detection.
    """

    def __init__(
        self,
        platforms: dict,
        color: tuple[int, int, int],
        thickness: int,
    ) -> None:
        self._platforms = platforms
        self._color = color
        self._thickness = thickness
        self._overlay = HighlightOverlay()
        self._dragging = False
        self._focus_locked = False
        self._locked_hwnd: int = 0
        # Must prevent GC of the callbacks
        self._hook_ref: WINEVENTPROC | None = None
        self._hook_handle: int = 0
        self._movesize_hook_ref: WINEVENTPROC | None = None
        self._movesize_hook_handle: int = 0

    def setup_on_thread(self) -> Callable | None:
        """Install the WinEventHook. Must be called from a message-pumping thread.

        Returns a cleanup callable that unhooks when called.
        """
        self._hook_ref = WINEVENTPROC(self._on_foreground_change)
        self._hook_handle = user32.SetWinEventHook(
            EVENT_SYSTEM_FOREGROUND,
            EVENT_SYSTEM_FOREGROUND,
            None,
            self._hook_ref,
            0,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )
        if not self._hook_handle:
            log_event(logger, logging.WARNING, "tracker.hook_install_failed")
            return None

        # Install move/size hook for drag detection
        self._movesize_hook_ref = WINEVENTPROC(self._on_movesize)
        self._movesize_hook_handle = user32.SetWinEventHook(
            EVENT_SYSTEM_MOVESIZESTART,
            EVENT_SYSTEM_MOVESIZEEND,
            None,
            self._movesize_hook_ref,
            0,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )

        log_event(logger, logging.INFO, "tracker.enabled")
        return self._cleanup

    def _cleanup(self) -> None:
        if self._hook_handle:
            user32.UnhookWinEvent(self._hook_handle)
            self._hook_handle = 0
        if self._movesize_hook_handle:
            user32.UnhookWinEvent(self._movesize_hook_handle)
            self._movesize_hook_handle = 0

    def _on_movesize(
        self,
        hook: int,
        event: int,
        hwnd: int,
        id_object: int,
        id_child: int,
        event_thread: int,
        event_time: int,
    ) -> None:
        if event == EVENT_SYSTEM_MOVESIZESTART:
            self._dragging = True
            self._overlay.hide()
        elif event == EVENT_SYSTEM_MOVESIZEEND:
            self._dragging = False
            # Re-check if the foreground window is a poker window
            fg = user32.GetForegroundWindow()
            if fg and is_poker_window(fg, self._platforms):
                self._overlay.show(fg, self._color, self._thickness, 0)

    def _on_foreground_change(
        self,
        hook: int,
        event: int,
        hwnd: int,
        id_object: int,
        id_child: int,
        event_thread: int,
        event_time: int,
    ) -> None:
        if not hwnd:
            return
        if self._dragging:
            return

        if is_poker_window(hwnd, self._platforms):
            if self._focus_locked and self._locked_hwnd and hwnd != self._locked_hwnd:
                # A different poker window grabbed focus while locked
                if _is_user_input_active():
                    # User clicked the other table — transfer lock
                    self._locked_hwnd = hwnd
                    self._overlay.show(hwnd, self._color, self._thickness, 0)
                else:
                    # Client programmatically focused another table — block it
                    _force_foreground(self._locked_hwnd)
                    self._overlay.show(self._locked_hwnd, self._color, self._thickness, 0)
                    return
            else:
                self._overlay.show(hwnd, self._color, self._thickness, 0)
        else:
            # Focus left poker — check focus lock
            if self._focus_locked and self._locked_hwnd and user32.IsWindow(self._locked_hwnd):
                if _is_user_input_active():
                    # User intentionally clicked away or Alt+Tabbed — release lock
                    self._focus_locked = False
                    self._locked_hwnd = 0
                    self._overlay.hide()
                else:
                    # Programmatic focus steal — re-focus the locked window
                    _force_foreground(self._locked_hwnd)
                    self._overlay.show(self._locked_hwnd, self._color, self._thickness, 0)
                    return
            else:
                self._focus_locked = False
                self._locked_hwnd = 0
                self._overlay.hide()

    def lock_focus(self, hwnd: int) -> None:
        """Lock focus to a poker window. Programmatic focus theft is reversed.

        Released automatically when user clicks away or Alt+Tabs.
        """
        self._focus_locked = True
        self._locked_hwnd = hwnd

    def unlock_focus(self) -> None:
        """Explicitly release focus lock."""
        self._focus_locked = False
        self._locked_hwnd = 0

    def show_for_hwnd(self, hwnd: int) -> None:
        """Immediately show the overlay for a specific hwnd (called by cycler)."""
        self._overlay.show(hwnd, self._color, self._thickness, 0)

    def hide(self) -> None:
        """Hide the overlay."""
        self._overlay.hide()

    def update_platforms(self, platforms: dict) -> None:
        self._platforms = platforms

    def update_style(self, color: tuple[int, int, int], thickness: int) -> None:
        """Update highlight style (called when settings change)."""
        self._color = color
        self._thickness = thickness
