from __future__ import annotations

import ctypes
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
    CS_HREDRAW,
    CS_VREDRAW,
)

_TRAY_CLASS_NAME = "TableNinjaTrayWnd"
_TRAY_CALLBACK_MSG = WM_APP + 1

_CMD_SETTINGS = 1
_CMD_TILE = 2
_CMD_EXIT = 3


class SystemTray:
    """System tray icon with right-click context menu."""

    def __init__(
        self,
        on_settings: Callable[[], None],
        on_tile: Callable[[], None],
        on_exit: Callable[[], None],
    ) -> None:
        self._on_settings = on_settings
        self._on_tile = on_tile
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
                print(f"WARNING: RegisterClassExW for tray failed (error {err})")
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
            print(f"WARNING: CreateWindowExW for tray failed (error {ctypes.get_last_error()})")
            return None

        # Add tray icon
        icon = user32.LoadIconW(None, IDI_APPLICATION)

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
            print(f"WARNING: Shell_NotifyIconW NIM_ADD failed (error {ctypes.get_last_error()})")

        print("System tray icon added.")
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
        user32.AppendMenuW(menu, MF_STRING, _CMD_TILE, "Tile Now")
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
        elif cmd == _CMD_TILE:
            self._on_tile()
        elif cmd == _CMD_EXIT:
            self._on_exit()
