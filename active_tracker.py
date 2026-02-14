from __future__ import annotations

import ctypes
import logging
import os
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

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _is_user_input_active() -> bool:
    """Check if the user is physically pressing a mouse button or Alt key."""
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


def _get_window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _get_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _get_process_name(hwnd: int) -> str:
    pid = ctypes.c_ulong(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == 0:
        return ""

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""

    try:
        size = ctypes.c_ulong(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return ""
        return os.path.basename(buf.value)
    finally:
        kernel32.CloseHandle(handle)


def _window_context(hwnd: int) -> dict[str, str]:
    return {
        "title": _get_window_title(hwnd),
        "class": _get_class_name(hwnd),
        "process": _get_process_name(hwnd),
    }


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
        tracking_config: dict | None = None,
    ) -> None:
        self._platforms = platforms
        self._color = color
        self._thickness = thickness
        self._overlay = HighlightOverlay()
        self._dragging = False
        self._focus_locked = False
        self._locked_hwnd: int = 0
        self._focus_guard_mode = "strict"
        self._focus_allowlist: list[str] = []
        self.update_tracking_config(tracking_config or {})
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

        poker_target = is_poker_window(hwnd, self._platforms)
        user_input = _is_user_input_active()

        if poker_target:
            self._handle_poker_focus(hwnd, user_input)
        else:
            self._handle_non_poker_focus(hwnd, user_input)

    def _handle_poker_focus(self, hwnd: int, user_input: bool) -> None:
        if self._focus_locked and self._locked_hwnd and hwnd != self._locked_hwnd:
            if user_input:
                # User intentionally switched poker table.
                self._locked_hwnd = hwnd
                self._overlay.show(hwnd, self._color, self._thickness, 0)
                log_event(logger, logging.INFO, "tracker.lock_transferred", mode=self._focus_guard_mode)
                return

            if self._focus_guard_mode in {"strict", "normal"} and not self._is_allowlisted(hwnd):
                _force_foreground(self._locked_hwnd)
                self._overlay.show(self._locked_hwnd, self._color, self._thickness, 0)
                log_event(logger, logging.INFO, "tracker.refocus_blocked", mode=self._focus_guard_mode)
                return

            # relaxed mode or allowlisted: accept new poker focus.
            self._locked_hwnd = hwnd

        self._overlay.show(hwnd, self._color, self._thickness, 0)

    def _handle_non_poker_focus(self, hwnd: int, user_input: bool) -> None:
        if self._focus_locked and self._locked_hwnd and user32.IsWindow(self._locked_hwnd):
            if user_input:
                self._release_lock("user_input")
                return

            if self._is_allowlisted(hwnd):
                self._release_lock("allowlist")
                return

            if self._focus_guard_mode == "strict":
                _force_foreground(self._locked_hwnd)
                self._overlay.show(self._locked_hwnd, self._color, self._thickness, 0)
                log_event(logger, logging.INFO, "tracker.refocus_non_poker", mode="strict")
                return

            # normal and relaxed both allow non-poker programmatic focus.
            self._release_lock("mode_relaxed")
            return

        self._focus_locked = False
        self._locked_hwnd = 0
        self._overlay.hide()

    def _release_lock(self, reason: str) -> None:
        self._focus_locked = False
        self._locked_hwnd = 0
        self._overlay.hide()
        log_event(logger, logging.INFO, "tracker.lock_released", reason=reason, mode=self._focus_guard_mode)

    def _is_allowlisted(self, hwnd: int) -> bool:
        if not self._focus_allowlist:
            return False
        ctx = _window_context(hwnd)
        title = ctx["title"].lower()
        class_name = ctx["class"].lower()
        process_name = ctx["process"].lower()

        for raw in self._focus_allowlist:
            token = raw.strip().lower()
            if not token:
                continue
            if token.startswith("title:") and token[6:].strip() in title:
                return True
            if token.startswith("class:") and token[6:].strip() in class_name:
                return True
            if token.startswith("process:") and token[8:].strip() in process_name:
                return True
            # Bare token: match any context field
            if token in title or token in class_name or token in process_name:
                return True

        return False

    def lock_focus(self, hwnd: int) -> None:
        """Lock focus to a poker window. Programmatic focus theft is reversed."""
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

    def update_tracking_config(self, tracking_config: dict) -> None:
        mode = str(tracking_config.get("focus_guard_mode", "strict")).strip().lower()
        if mode not in {"strict", "normal", "relaxed"}:
            mode = "strict"
        self._focus_guard_mode = mode

        allowlist = tracking_config.get("focus_allowlist", [])
        if isinstance(allowlist, list):
            self._focus_allowlist = [str(v).strip() for v in allowlist if str(v).strip()]
        else:
            self._focus_allowlist = []

        log_event(
            logger,
            logging.INFO,
            "tracker.config_updated",
            mode=self._focus_guard_mode,
            allowlist_count=len(self._focus_allowlist),
        )
