from __future__ import annotations

import ctypes
import logging
import threading
from typing import Callable

from win32_types import (
    user32,
    MSG,
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_NOREPEAT,
    WM_HOTKEY,
    WM_QUIT,
)
from logging_setup import log_event

_MOD_MAP = {
    "ctrl": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "alt": MOD_ALT,
}

_VK_MAP = {
    **{chr(c).lower(): c for c in range(0x41, 0x5B)},  # a-z -> VK_A-VK_Z
    **{chr(c): c for c in range(0x30, 0x3A)},  # 0-9
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73,
    "f5": 0x74, "f6": 0x75, "f7": 0x76, "f8": 0x77,
    "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}
logger = logging.getLogger("tableninja.hotkeys")


def parse_hotkey_string(hotkey_str: str) -> tuple[int, int]:
    """Parse 'ctrl+shift+t' into (modifiers, vk_code)."""
    parts = [p.strip().lower() for p in hotkey_str.split("+")]
    modifiers = MOD_NOREPEAT
    vk = 0
    for part in parts:
        if part in _MOD_MAP:
            modifiers |= _MOD_MAP[part]
        elif part in _VK_MAP:
            vk = _VK_MAP[part]
        else:
            raise ValueError(f"Unknown hotkey component: '{part}'")
    if vk == 0:
        raise ValueError(f"No key found in hotkey string: '{hotkey_str}'")
    return modifiers, vk


class HotkeyListener:
    """Listens for multiple global hotkeys and dispatches callbacks.

    Args:
        hotkeys: Mapping of hotkey ID to (hotkey_string, callback).
                 Example: {1: ("ctrl+shift+t", tile_fn), 2: ("f5", next_fn)}
        on_thread_ready: Callables invoked on the hotkey thread before the
                         message loop. Each may return a cleanup callable
                         (called in reverse order after the loop exits).
    """

    def __init__(
        self,
        hotkeys: dict[int, tuple[str, Callable[[], None]]],
        on_thread_ready: list[Callable[[], Callable | None]] | None = None,
    ):
        self._hotkeys = hotkeys
        self._on_thread_ready = on_thread_ready or []
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)

    def _run(self) -> None:
        self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()

        registered_ids: list[int] = []
        callbacks: dict[int, Callable[[], None]] = {}

        for hk_id, (hk_str, callback) in self._hotkeys.items():
            modifiers, vk = parse_hotkey_string(hk_str)
            if not user32.RegisterHotKey(None, hk_id, modifiers, vk):
                err = ctypes.get_last_error()
                log_event(
                    logger,
                    logging.ERROR,
                    "hotkey.register_failed",
                    hotkey=hk_str,
                    hotkey_id=hk_id,
                    error=err,
                )
                continue
            registered_ids.append(hk_id)
            callbacks[hk_id] = callback
            log_event(
                logger,
                logging.INFO,
                "hotkey.registered",
                hotkey=hk_str,
                hotkey_id=hk_id,
            )

        # Run on_thread_ready hooks and collect cleanups
        cleanups: list[Callable] = []
        for setup_fn in self._on_thread_ready:
            cleanup = setup_fn()
            if cleanup:
                cleanups.append(cleanup)

        msg = MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == WM_HOTKEY and msg.wParam in callbacks:
                log_event(
                    logger,
                    logging.DEBUG,
                    "hotkey.triggered",
                    hotkey_id=int(msg.wParam),
                )
                callbacks[msg.wParam]()
            else:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

        # Cleanup in reverse order
        for cleanup in reversed(cleanups):
            cleanup()

        for hk_id in registered_ids:
            user32.UnregisterHotKey(None, hk_id)
        log_event(logger, logging.INFO, "hotkey.listener_stopped")
