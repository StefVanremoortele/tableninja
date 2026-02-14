from __future__ import annotations

import ctypes
import math
from dataclasses import dataclass
from ctypes import wintypes

from win32_types import (
    user32,
    SWP_NOZORDER,
    SWP_NOACTIVATE,
    SWP_SHOWWINDOW,
    SW_RESTORE,
    HWND_TOP,
)
from monitor_info import MonitorWorkArea
from window_finder import PokerWindow


@dataclass
class WindowPlacement:
    """Computed position for a poker window."""

    hwnd: int
    x: int
    y: int
    width: int
    height: int


def _get_window_size(hwnd: int) -> tuple[int, int] | None:
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    return width, height


def _clamp(value: int, lower: int, upper: int) -> int:
    if upper < lower:
        return lower
    return max(lower, min(value, upper))


def _calculate_grid(num_windows: int, cols: int, rows: int) -> tuple[int, int]:
    """Return (cols, rows) for a grid that fits num_windows.

    If cols and rows are both specified, use those directly.
    Otherwise auto-calculate a reasonable grid.
    """
    if cols > 0 and rows > 0:
        return cols, rows
    if cols > 0:
        return cols, math.ceil(num_windows / cols)
    if rows > 0:
        return math.ceil(num_windows / rows), rows
    # Auto: prefer wider-than-tall (poker tables are landscape)
    cols = math.ceil(math.sqrt(num_windows))
    rows = math.ceil(num_windows / cols)
    return cols, rows


def _select_monitors(
    monitors: list[MonitorWorkArea], grid_config: dict
) -> list[MonitorWorkArea]:
    """Select which monitors to tile on based on config.

    Supports "monitor_indices" (list of indices) or legacy "monitors" (count).
    """
    indices = grid_config.get("monitor_indices")
    if isinstance(indices, list):
        selected = []
        for idx in indices:
            if 0 <= idx < len(monitors):
                selected.append(monitors[idx])
        return selected

    # Legacy: "monitors" as integer count (first N)
    num = min(len(monitors), grid_config.get("monitors", len(monitors)))
    return monitors[:num]


def _distribute_windows(
    windows: list[PokerWindow],
    num_monitors: int,
    distribution: str,
) -> list[list[PokerWindow]]:
    """Split windows across monitors."""
    groups: list[list[PokerWindow]] = [[] for _ in range(num_monitors)]

    if distribution == "fill_first":
        per_monitor = math.ceil(len(windows) / num_monitors)
        for i, w in enumerate(windows):
            mon_idx = min(i // per_monitor, num_monitors - 1)
            groups[mon_idx].append(w)
    else:
        # "balanced" - round-robin
        for i, w in enumerate(windows):
            groups[i % num_monitors].append(w)

    return groups


def compute_placements(
    windows: list[PokerWindow],
    monitors: list[MonitorWorkArea],
    grid_config: dict,
    platforms: dict | None = None,
) -> list[WindowPlacement]:
    """Compute where each window should be placed.

    Distributes windows across monitors, then tiles each monitor's
    windows in a grid within that monitor's work area.

    If platforms is provided, windows whose platform has a "monitor" value
    are routed to that specific physical monitor index. Remaining windows
    are distributed across active monitors per grid_config.

    Returns placements in visual order: monitors sorted left-to-right,
    windows within each monitor in grid order (left-to-right, top-to-bottom).
    """
    if not windows or not monitors:
        return []

    padding = grid_config.get("padding", 0)
    gap = grid_config.get("gap", 0)
    distribution = grid_config.get("distribution", "balanced")
    resize_mode = grid_config.get("resize_mode", "resize_fill")

    active_monitors = _select_monitors(monitors, grid_config)

    if not active_monitors:
        print("WARNING: No valid monitors selected. Check 'monitor_indices' in config.")
        return []

    # Deduplicate monitors (handles e.g. [1, 1] in config)
    seen_ids: set[int] = set()
    deduped_monitors: list[MonitorWorkArea] = []
    for m in active_monitors:
        mid = id(m)
        if mid not in seen_ids:
            seen_ids.add(mid)
            deduped_monitors.append(m)
    active_monitors = deduped_monitors

    # Build per-monitor buckets: {monitor_index_in_all: [windows]}
    # monitor_index_in_all is the index into the full `monitors` list
    monitor_buckets: dict[int, list[PokerWindow]] = {}
    for m in active_monitors:
        idx = monitors.index(m)
        monitor_buckets[idx] = []

    remaining: list[PokerWindow] = []

    for w in windows:
        assigned_monitor = None
        if platforms and w.platform in platforms:
            assigned_monitor = platforms[w.platform].get("monitor")

        if assigned_monitor is not None and 0 <= assigned_monitor < len(monitors):
            # Route to specific physical monitor
            if assigned_monitor not in monitor_buckets:
                monitor_buckets[assigned_monitor] = []
            monitor_buckets[assigned_monitor].append(w)
        else:
            remaining.append(w)

    # Distribute remaining windows across active monitors
    if remaining and active_monitors:
        active_indices = [monitors.index(m) for m in active_monitors]
        groups = _distribute_windows(remaining, len(active_indices), distribution)
        for ai, group in zip(active_indices, groups):
            if ai not in monitor_buckets:
                monitor_buckets[ai] = []
            monitor_buckets[ai].extend(group)

    # Build placements sorted by monitor position (left-to-right)
    placements: list[WindowPlacement] = []

    for mon_idx in sorted(monitor_buckets.keys()):
        group_windows = monitor_buckets[mon_idx]
        if not group_windows:
            continue
        monitor = monitors[mon_idx]

        per_monitor = grid_config.get("per_monitor", {})
        cols, rows = _calculate_grid(
            len(group_windows),
            per_monitor.get("cols", 0),
            per_monitor.get("rows", 0),
        )

        usable_w = monitor.width - 2 * padding - max(0, cols - 1) * gap
        usable_h = monitor.height - 2 * padding - max(0, rows - 1) * gap
        cell_w = usable_w // cols
        cell_h = usable_h // rows

        window_size = grid_config.get("window_size")
        default_w = window_size["width"] if window_size else cell_w
        default_h = window_size["height"] if window_size else cell_h

        for idx, pw in enumerate(group_windows):
            col = idx % cols
            row = idx // cols
            if row >= rows:
                break  # more windows than grid slots on this monitor
            x = monitor.x + padding + col * (cell_w + gap)
            y = monitor.y + padding + row * (cell_h + gap)

            win_w = default_w
            win_h = default_h

            if resize_mode == "move_only":
                source_size = _get_window_size(pw.hwnd)
                if source_size:
                    win_w, win_h = source_size
                    max_x = monitor.right - win_w
                    max_y = monitor.bottom - win_h
                    x = _clamp(x, monitor.x, max_x)
                    y = _clamp(y, monitor.y, max_y)
            elif resize_mode == "ratio_fit":
                source_size = _get_window_size(pw.hwnd)
                if source_size:
                    src_w, src_h = source_size
                    if src_w > 0 and src_h > 0 and cell_w > 0 and cell_h > 0:
                        scale = min(cell_w / src_w, cell_h / src_h)
                        fit_w = max(1, int(src_w * scale))
                        fit_h = max(1, int(src_h * scale))
                        x = x + (cell_w - fit_w) // 2
                        y = y + (cell_h - fit_h) // 2
                        win_w = fit_w
                        win_h = fit_h

            placements.append(
                WindowPlacement(hwnd=pw.hwnd, x=x, y=y, width=win_w, height=win_h)
            )

    return placements


def apply_placements(placements: list[WindowPlacement]) -> None:
    """Move and resize windows to their computed positions."""
    for p in placements:
        # Restore minimized windows first
        if user32.IsIconic(p.hwnd):
            user32.ShowWindow(p.hwnd, SW_RESTORE)

        user32.SetWindowPos(
            p.hwnd,
            HWND_TOP,
            p.x,
            p.y,
            p.width,
            p.height,
            SWP_NOZORDER | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
