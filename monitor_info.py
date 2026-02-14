from __future__ import annotations

import ctypes
from dataclasses import dataclass

from win32_types import user32, MONITORINFO, MONITORENUMPROC

MONITORINFOF_PRIMARY = 0x00000001


@dataclass
class MonitorWorkArea:
    """A monitor's usable work area (excludes taskbar)."""

    x: int
    y: int
    width: int
    height: int
    is_primary: bool

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


def get_monitors() -> list[MonitorWorkArea]:
    """Enumerate all monitors and return their work areas.

    Sorted left-to-right by x coordinate so monitor indices are predictable:
    monitor 0 is the leftmost, monitor 1 is next, etc.
    """
    monitors: list[MonitorWorkArea] = []

    def callback(hmonitor, hdc, lprect, lparam):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            work = info.rcWork
            monitors.append(
                MonitorWorkArea(
                    x=work.left,
                    y=work.top,
                    width=work.right - work.left,
                    height=work.bottom - work.top,
                    is_primary=bool(info.dwFlags & MONITORINFOF_PRIMARY),
                )
            )
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)
    monitors.sort(key=lambda m: (m.x, m.y))
    return monitors
