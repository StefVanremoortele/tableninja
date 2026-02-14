from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

from win32_types import (
    user32,
    gdi32,
    kernel32,
    WNDCLASSEXW,
    WNDPROC,
    PAINTSTRUCT,
    WS_POPUP,
    WS_EX_LAYERED,
    WS_EX_TRANSPARENT,
    WS_EX_TOPMOST,
    WS_EX_TOOLWINDOW,
    WS_EX_NOACTIVATE,
    CS_HREDRAW,
    CS_VREDRAW,
    LWA_COLORKEY,
    HWND_TOPMOST,
    WM_PAINT,
    WM_TIMER,
    SWP_NOACTIVATE,
    SWP_SHOWWINDOW,
    SW_SHOWNA,
)
from logging_setup import log_event

# Magenta used as the color key (transparent)
_COLOR_KEY = 0x00FF00FF  # COLORREF: 0x00BBGGRR -> magenta

_TIMER_ID = 1
_CLASS_NAME = "TableNinjaOverlay"
_class_registered = False
logger = logging.getLogger("tableninja.overlay")


class HighlightOverlay:
    """Transparent overlay window that draws a colored border around a target window."""

    def __init__(self) -> None:
        self._hwnd: int = 0
        self._color: tuple[int, int, int] = (255, 165, 0)
        self._thickness: int = 4
        self._auto_dismiss_ms: int = 3000
        # Must store the WNDPROC reference to prevent garbage collection
        self._wndproc_ref: WNDPROC | None = None

    def show(
        self,
        target_hwnd: int,
        color: tuple[int, int, int],
        thickness: int,
        auto_dismiss_ms: int,
    ) -> None:
        """Show the overlay border around the target window."""
        self._color = color
        self._thickness = thickness
        self._auto_dismiss_ms = auto_dismiss_ms

        rect = wintypes.RECT()
        if not user32.GetWindowRect(target_hwnd, ctypes.byref(rect)):
            return

        x = rect.left
        y = rect.top
        w = rect.right - rect.left
        h = rect.bottom - rect.top

        if self._hwnd and user32.IsWindow(self._hwnd):
            # Reposition existing overlay
            user32.SetWindowPos(
                self._hwnd, HWND_TOPMOST, x, y, w, h,
                SWP_NOACTIVATE | SWP_SHOWWINDOW,
            )
            user32.InvalidateRect(self._hwnd, None, True)
            user32.UpdateWindow(self._hwnd)
        else:
            self._create_window(x, y, w, h)

        # Reset auto-dismiss timer
        if self._hwnd:
            user32.KillTimer(self._hwnd, _TIMER_ID)
            if self._auto_dismiss_ms > 0:
                user32.SetTimer(self._hwnd, _TIMER_ID, self._auto_dismiss_ms, None)

    def hide(self) -> None:
        """Destroy the overlay window."""
        if self._hwnd and user32.IsWindow(self._hwnd):
            user32.KillTimer(self._hwnd, _TIMER_ID)
            user32.DestroyWindow(self._hwnd)
        self._hwnd = 0

    def _create_window(self, x: int, y: int, w: int, h: int) -> None:
        global _class_registered

        hinstance = kernel32.GetModuleHandleW(None)

        if not _class_registered:
            self._wndproc_ref = WNDPROC(self._wndproc)

            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.style = CS_HREDRAW | CS_VREDRAW
            wc.lpfnWndProc = self._wndproc_ref
            wc.cbClsExtra = 0
            wc.cbWndExtra = 0
            wc.hInstance = hinstance
            wc.hIcon = None
            wc.hCursor = None
            wc.hbrBackground = None
            wc.lpszMenuName = None
            wc.lpszClassName = _CLASS_NAME
            wc.hIconSm = None

            if not user32.RegisterClassExW(ctypes.byref(wc)):
                err = ctypes.get_last_error()
                log_event(logger, logging.ERROR, "overlay.register_class_failed", error=err)
                return
            _class_registered = True
        elif self._wndproc_ref is None:
            # Class already registered but we need to keep our callback alive
            self._wndproc_ref = WNDPROC(self._wndproc)

        ex_style = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE

        self._hwnd = user32.CreateWindowExW(
            ex_style,
            _CLASS_NAME,
            "TableNinja Overlay",
            WS_POPUP,
            x, y, w, h,
            None, None, hinstance, None,
        )

        if not self._hwnd:
            err = ctypes.get_last_error()
            log_event(logger, logging.ERROR, "overlay.create_window_failed", error=err)
            return

        # Set color key transparency: magenta pixels become transparent
        user32.SetLayeredWindowAttributes(self._hwnd, _COLOR_KEY, 0, LWA_COLORKEY)
        user32.ShowWindow(self._hwnd, SW_SHOWNA)
        user32.UpdateWindow(self._hwnd)

    def _wndproc(
        self, hwnd: int, msg: int, wparam: int, lparam: int
    ) -> int:
        if msg == WM_PAINT:
            self._on_paint(hwnd)
            return 0

        if msg == WM_TIMER and wparam == _TIMER_ID:
            self.hide()
            return 0

        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _on_paint(self, hwnd: int) -> None:
        ps = PAINTSTRUCT()
        hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
        if not hdc:
            return

        rc = ps.rcPaint
        full_w = rc.right - rc.left
        full_h = rc.bottom - rc.top

        # Fill entire area with magenta (color key = transparent)
        magenta_brush = gdi32.CreateSolidBrush(_COLOR_KEY)
        full_rect = wintypes.RECT(rc.left, rc.top, rc.right, rc.bottom)
        user32.FillRect(hdc, ctypes.byref(full_rect), magenta_brush)
        gdi32.DeleteObject(magenta_brush)

        # Draw border strips in highlight color
        r, g, b = self._color
        color_ref = r | (g << 8) | (b << 16)
        border_brush = gdi32.CreateSolidBrush(color_ref)
        t = self._thickness

        # Top strip
        top_rect = wintypes.RECT(rc.left, rc.top, rc.right, rc.top + t)
        user32.FillRect(hdc, ctypes.byref(top_rect), border_brush)

        # Bottom strip
        bottom_rect = wintypes.RECT(rc.left, rc.bottom - t, rc.right, rc.bottom)
        user32.FillRect(hdc, ctypes.byref(bottom_rect), border_brush)

        # Left strip
        left_rect = wintypes.RECT(rc.left, rc.top + t, rc.left + t, rc.bottom - t)
        user32.FillRect(hdc, ctypes.byref(left_rect), border_brush)

        # Right strip
        right_rect = wintypes.RECT(rc.right - t, rc.top + t, rc.right, rc.bottom - t)
        user32.FillRect(hdc, ctypes.byref(right_rect), border_brush)

        gdi32.DeleteObject(border_brush)
        user32.EndPaint(hwnd, ctypes.byref(ps))
