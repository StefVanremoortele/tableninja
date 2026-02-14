from __future__ import annotations

import ctypes
import logging
import os
from ctypes import wintypes
from typing import Callable

from win32_types import (
    user32,
    kernel32,
    shell32,
    WNDCLASSEXW,
    WNDPROC,
    NOTIFYICONDATAW,
    NIM_ADD,
    NIM_DELETE,
    NIF_MESSAGE,
    NIF_ICON,
    NIF_TIP,
    WM_APP,
    WM_RBUTTONUP,
    WM_LBUTTONDBLCLK,
    WM_DESTROY,
    MF_STRING,
    MF_SEPARATOR,
    TPM_RETURNCMD,
    TPM_NONOTIFY,
    IDI_APPLICATION,
    IMAGE_ICON,
    LR_LOADFROMFILE,
    LR_DEFAULTSIZE,
    CS_HREDRAW,
    CS_VREDRAW,
)
from logging_setup import log_event

_TRAY_CLASS_NAME = "TableNinjaTrayWnd"
_TRAY_CALLBACK_MSG = WM_APP + 1

_CMD_SETTINGS = 1
_CMD_TILE_ALL = 2
_CMD_TILE_ACTIVE = 3
_CMD_TILE_PLATFORM = 4
_CMD_MINIMIZE_ALL = 5
_CMD_RESTORE_ALL = 6
_CMD_MAXIMIZE_ACTIVE = 7
_CMD_EXPORT_DIAGNOSTICS = 8
_CMD_EXIT = 9
logger = logging.getLogger("tableninja.tray")


def _load_tray_icon() -> int:
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "tableninja.ico")
    icon_handle = 0
    if os.path.exists(icon_path):
        loaded = user32.LoadImageW(
            None,
            icon_path,
            IMAGE_ICON,
            16,
            16,
            LR_LOADFROMFILE | LR_DEFAULTSIZE,
        )
        icon_handle = int(loaded) if loaded else 0
    if icon_handle:
        return icon_handle
    fallback = user32.LoadIconW(None, IDI_APPLICATION)
    return int(fallback) if fallback else 0


class SystemTray:
    """System tray icon with right-click context menu."""

    def __init__(
        self,
        on_settings: Callable[[], None],
        on_tile_all: Callable[[], None],
        on_tile_active_monitor: Callable[[], None],
        on_tile_platform: Callable[[], None],
        on_minimize_all: Callable[[], None],
        on_restore_all: Callable[[], None],
        on_maximize_active: Callable[[], None],
        on_export_diagnostics: Callable[[], None] | None,
        on_exit: Callable[[], None],
    ) -> None:
        self._on_settings = on_settings
        self._on_tile_all = on_tile_all
        self._on_tile_active_monitor = on_tile_active_monitor
        self._on_tile_platform = on_tile_platform
        self._on_minimize_all = on_minimize_all
        self._on_restore_all = on_restore_all
        self._on_maximize_active = on_maximize_active
        self._on_export_diagnostics = on_export_diagnostics
        self._on_exit = on_exit
        self._hwnd: int = 0
        self._nid: NOTIFYICONDATAW | None = None
        # Must prevent GC of the wndproc callback
        self._wndproc_ref: WNDPROC | None = None

    def setup_on_thread(self) -> Callable | None:
        """Create hidden window and tray icon. Must be called on message-pumping thread.

        Returns a cleanup callable.
        """
        hinstance = kernel32.GetModuleHandleW(None)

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
        wc.lpszClassName = _TRAY_CLASS_NAME
        wc.hIconSm = None

        if not user32.RegisterClassExW(ctypes.byref(wc)):
            err = ctypes.get_last_error()
            # Class may already be registered from a previous run
            if err != 1410:  # ERROR_CLASS_ALREADY_EXISTS
                log_event(logger, logging.WARNING, "tray.register_class_failed", error=err)
                return None

        self._hwnd = user32.CreateWindowExW(
            0,
            _TRAY_CLASS_NAME,
            "TableNinja Tray",
            0,  # no visible style
            0, 0, 0, 0,
            None, None, hinstance, None,
        )

        if not self._hwnd:
            log_event(
                logger,
                logging.WARNING,
                "tray.create_window_failed",
                error=ctypes.get_last_error(),
            )
            return None

        # Add tray icon
        icon = _load_tray_icon()

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = _TRAY_CALLBACK_MSG
        nid.hIcon = icon
        nid.szTip = "TableNinja"
        self._nid = nid

        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            log_event(
                logger,
                logging.WARNING,
                "tray.icon_add_failed",
                error=ctypes.get_last_error(),
            )

        log_event(logger, logging.INFO, "tray.icon_added")
        return self._cleanup

    def _cleanup(self) -> None:
        if self._nid and self._hwnd:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
        if self._hwnd:
            user32.DestroyWindow(self._hwnd)
            self._hwnd = 0

    def _wndproc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == _TRAY_CALLBACK_MSG:
            if lparam == WM_RBUTTONUP:
                self._show_context_menu()
                return 0
            if lparam == WM_LBUTTONDBLCLK:
                self._on_settings()
                return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _show_context_menu(self) -> None:
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))

        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING, _CMD_SETTINGS, "Settings...")
        user32.AppendMenuW(menu, MF_STRING, _CMD_TILE_ALL, "Tile All")
        user32.AppendMenuW(menu, MF_STRING, _CMD_TILE_ACTIVE, "Tile Active Monitor")
        user32.AppendMenuW(menu, MF_STRING, _CMD_TILE_PLATFORM, "Tile Platform Filter")
        user32.AppendMenuW(menu, MF_STRING, _CMD_MINIMIZE_ALL, "Minimize All Tables")
        user32.AppendMenuW(menu, MF_STRING, _CMD_RESTORE_ALL, "Restore All Tables")
        user32.AppendMenuW(menu, MF_STRING, _CMD_MAXIMIZE_ACTIVE, "Maximize Active Table")
        if self._on_export_diagnostics:
            user32.AppendMenuW(menu, MF_STRING, _CMD_EXPORT_DIAGNOSTICS, "Export Diagnostics")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, _CMD_EXIT, "Exit")

        # Required before TrackPopupMenu to ensure the menu dismisses properly
        user32.SetForegroundWindow(self._hwnd)

        cmd = user32.TrackPopupMenu(
            menu, TPM_RETURNCMD | TPM_NONOTIFY,
            pt.x, pt.y, 0, self._hwnd, None,
        )
        user32.DestroyMenu(menu)

        if cmd == _CMD_SETTINGS:
            self._on_settings()
        elif cmd == _CMD_TILE_ALL:
            self._on_tile_all()
        elif cmd == _CMD_TILE_ACTIVE:
            self._on_tile_active_monitor()
        elif cmd == _CMD_TILE_PLATFORM:
            self._on_tile_platform()
        elif cmd == _CMD_MINIMIZE_ALL:
            self._on_minimize_all()
        elif cmd == _CMD_RESTORE_ALL:
            self._on_restore_all()
        elif cmd == _CMD_MAXIMIZE_ACTIVE:
            self._on_maximize_active()
        elif cmd == _CMD_EXPORT_DIAGNOSTICS and self._on_export_diagnostics:
            self._on_export_diagnostics()
        elif cmd == _CMD_EXIT:
            self._on_exit()
