from __future__ import annotations

import ctypes
import logging
import os
import sys
import time
from ctypes import wintypes
from datetime import datetime

from window_finder import find_poker_tables
from window_finder import is_poker_window
from monitor_info import get_monitors, MonitorWorkArea
from tiler import compute_placements, apply_placements
from hotkey_loop import HotkeyListener
from window_cycler import WindowCycler
from active_tracker import ActiveWindowTracker
from system_tray import SystemTray
from settings_dialog import open_settings_dialog
from win32_types import user32
from win32_types import SW_MINIMIZE, SW_RESTORE, SW_MAXIMIZE
from win32_types import SWP_NOZORDER, SWP_NOACTIVATE
from config_manager import ConfigValidationError, load_config_file, save_config_file
from diagnostics import export_diagnostics
from logging_setup import configure_logging, log_event, sanitize_window_title

CONFIG_FILE = "config.json"
logger = logging.getLogger("tableninja.main")


def _set_dpi_aware() -> None:
    """Enable per-monitor DPI awareness so coordinates are in physical pixels."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _config_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), CONFIG_FILE)


def load_config() -> dict:
    path = _config_path()
    if not os.path.exists(path):
        print(f"ERROR: Config file not found: {path}")
        sys.exit(1)

    try:
        config, changed, migration_notes = load_config_file(path)
    except ConfigValidationError as exc:
        print("ERROR: Invalid config.json")
        for err in exc.errors:
            print(f"  - {err}")
        sys.exit(1)

    for note in migration_notes:
        print(f"INFO: {note}")

    if changed:
        save_config_file(path, config)
        print("INFO: Saved normalized config.json")

    return config


def _resolve_tile_hotkeys(config: dict) -> dict[str, str]:
    """Return hotkey strings with backward-compatible defaults."""
    tile_all = config.get("hotkey_tile_all", config.get("hotkey", "ctrl+shift+t"))
    return {
        "tile_all": tile_all,
        "tile_active_monitor": config.get("hotkey_tile_active_monitor", "ctrl+shift+a"),
        "tile_platform": config.get("hotkey_tile_platform", "ctrl+shift+p"),
    }


def _resolve_window_state_hotkeys(config: dict) -> dict[str, str]:
    return {
        "minimize_all": config.get("hotkey_minimize_all", "ctrl+shift+m"),
        "restore_all": config.get("hotkey_restore_all", "ctrl+shift+r"),
        "maximize_active": config.get("hotkey_maximize_active", "ctrl+shift+x"),
    }


def _resolve_platform_filter(config: dict, platforms: dict) -> list[str]:
    """Resolve platform filter from config; defaults to all configured platforms."""
    raw_filter = config.get("layout_commands", {}).get("platform_filter", [])
    if isinstance(raw_filter, list):
        normalized = [str(p).strip() for p in raw_filter if str(p).strip()]
    else:
        normalized = []

    valid = [p for p in normalized if p in platforms]
    if valid:
        return valid
    return list(platforms.keys())


def _monitor_index_for_point(
    x: int, y: int, monitors: list[MonitorWorkArea]
) -> int | None:
    for idx, monitor in enumerate(monitors):
        if monitor.x <= x < monitor.right and monitor.y <= y < monitor.bottom:
            return idx
    return None


def _monitor_index_for_hwnd(hwnd: int, monitors: list[MonitorWorkArea]) -> int | None:
    if not hwnd:
        return None
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    center_x = (rect.left + rect.right) // 2
    center_y = (rect.top + rect.bottom) // 2
    return _monitor_index_for_point(center_x, center_y, monitors)


def _get_active_monitor_index(monitors: list[MonitorWorkArea]) -> int | None:
    fg_hwnd = user32.GetForegroundWindow()
    return _monitor_index_for_hwnd(fg_hwnd, monitors)


def _anchor_window_within_monitor(hwnd: int, monitor: MonitorWorkArea) -> bool:
    """Move window to a valid top-left position inside monitor work area."""
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return False

    width = max(1, rect.right - rect.left)
    height = max(1, rect.bottom - rect.top)
    max_x = monitor.right - width
    max_y = monitor.bottom - height

    if max_x < monitor.x:
        x = monitor.x
    else:
        x = min(max(rect.left, monitor.x), max_x)

    if max_y < monitor.y:
        y = monitor.y
    else:
        y = min(max(rect.top, monitor.y), max_y)

    return bool(
        user32.SetWindowPos(
            hwnd,
            0,
            x,
            y,
            width,
            height,
            SWP_NOZORDER | SWP_NOACTIVATE,
        )
    )


def tile_tables(config_holder: list[dict], cycler: WindowCycler, mode: str = "all") -> None:
    """Find poker tables, compute layout, move windows."""
    config = config_holder[0]
    ts = datetime.now().strftime("%H:%M:%S")

    # Dismiss any active cycling state
    cycler.dismiss()

    platforms = config["platforms"]
    tables = find_poker_tables(platforms)

    if not tables:
        print(f"  [{ts}] No poker tables found.")
        log_event(logger, logging.INFO, "tile.no_tables", mode=mode)
        return

    monitors = get_monitors()
    if not monitors:
        print(f"  [{ts}] No monitors detected.")
        log_event(logger, logging.WARNING, "tile.no_monitors", mode=mode)
        return

    grid_config = dict(config.get("grid", {}))
    mode_label = mode

    if mode == "platform":
        platform_filter = _resolve_platform_filter(config, platforms)
        tables = [t for t in tables if t.platform in platform_filter]
        mode_label = f"platform ({', '.join(platform_filter)})"
        log_event(logger, logging.INFO, "tile.platform_filter", filter=platform_filter)
    elif mode == "active_monitor":
        active_monitor = _get_active_monitor_index(monitors)
        if active_monitor is None:
            print(f"  [{ts}] Could not determine active monitor.")
            log_event(logger, logging.WARNING, "tile.active_monitor_not_found")
            return
        tables = [t for t in tables if _monitor_index_for_hwnd(t.hwnd, monitors) == active_monitor]
        grid_config["monitor_indices"] = [active_monitor]
        mode_label = f"active_monitor (monitor {active_monitor})"
        log_event(logger, logging.INFO, "tile.active_monitor", monitor_index=active_monitor)

    if not tables:
        print(f"  [{ts}] No poker tables found for mode '{mode_label}'.")
        log_event(logger, logging.INFO, "tile.no_tables_for_mode", mode=mode_label)
        return

    print(f"  [{ts}] Found {len(tables)} table(s) across {len(monitors)} monitor(s) for mode '{mode_label}':")
    log_event(
        logger,
        logging.INFO,
        "tile.tables_found",
        mode=mode_label,
        table_count=len(tables),
        monitor_count=len(monitors),
    )
    for t in tables:
        print(f"         - [{t.platform}] {t.title}")
        log_event(
            logger,
            logging.DEBUG,
            "tile.table",
            platform=t.platform,
            title=sanitize_window_title(t.title),
        )

    placements = compute_placements(tables, monitors, grid_config, platforms=platforms)
    apply_placements(placements)
    print(f"  [{ts}] Tiled {len(placements)} window(s).")
    log_event(
        logger,
        logging.INFO,
        "tile.applied",
        mode=mode_label,
        placements=len(placements),
    )

    # Store tile order so cycling follows visual grid order
    cycler.set_tile_order([p.hwnd for p in placements])


def minimize_all_tables(config_holder: list[dict], cycler: WindowCycler) -> None:
    config = config_holder[0]
    ts = datetime.now().strftime("%H:%M:%S")
    cycler.dismiss()
    tables = find_poker_tables(config["platforms"])
    if not tables:
        print(f"  [{ts}] No poker tables found to minimize.")
        log_event(logger, logging.INFO, "window_state.minimize_none")
        return
    for t in tables:
        user32.ShowWindow(t.hwnd, SW_MINIMIZE)
    print(f"  [{ts}] Minimized {len(tables)} table(s).")
    log_event(logger, logging.INFO, "window_state.minimized", count=len(tables))


def restore_all_tables(config_holder: list[dict], cycler: WindowCycler) -> None:
    config = config_holder[0]
    ts = datetime.now().strftime("%H:%M:%S")
    cycler.dismiss()
    tables = find_poker_tables(config["platforms"])
    if not tables:
        print(f"  [{ts}] No poker tables found to restore.")
        log_event(logger, logging.INFO, "window_state.restore_none")
        return
    for t in tables:
        user32.ShowWindow(t.hwnd, SW_RESTORE)
    print(f"  [{ts}] Restored {len(tables)} table(s).")
    log_event(logger, logging.INFO, "window_state.restored", count=len(tables))


def maximize_active_table(config_holder: list[dict], cycler: WindowCycler) -> None:
    config = config_holder[0]
    ts = datetime.now().strftime("%H:%M:%S")
    cycler.dismiss()
    hwnd = user32.GetForegroundWindow()
    if not hwnd or not is_poker_window(hwnd, config["platforms"]):
        print(f"  [{ts}] Active window is not a poker table.")
        log_event(logger, logging.INFO, "window_state.maximize_skipped")
        return
    monitors = get_monitors()
    monitor_index = _monitor_index_for_hwnd(hwnd, monitors) if monitors else None

    # Force normal state first so positioning affects the eventual maximize monitor.
    user32.ShowWindow(hwnd, SW_RESTORE)
    if monitor_index is not None:
        _anchor_window_within_monitor(hwnd, monitors[monitor_index])
    user32.ShowWindow(hwnd, SW_MAXIMIZE)
    print(f"  [{ts}] Maximized active poker table.")
    log_event(
        logger,
        logging.INFO,
        "window_state.maximized_active",
        hwnd=hwnd,
        monitor_index=monitor_index,
    )


def main() -> None:
    _set_dpi_aware()
    config = load_config()
    configure_logging(config, os.path.dirname(os.path.abspath(__file__)))
    log_event(logger, logging.INFO, "app.start")
    config_holder: list[dict] = [config]

    print("=" * 55)
    print("  TableNinja Window Manager")
    print("=" * 55)
    print()

    monitors = get_monitors()
    print(f"Monitors detected: {len(monitors)}")
    log_event(logger, logging.INFO, "app.monitors_detected", monitor_count=len(monitors))
    for i, m in enumerate(monitors):
        tag = " [primary]" if m.is_primary else ""
        print(f"  Monitor {i}: {m.width}x{m.height} at ({m.x},{m.y}){tag}")
    print()

    # Cycling / highlight config
    cycling_config = config.get("cycling", {})
    color = tuple(cycling_config.get("highlight_color", [255, 165, 0]))
    thickness = cycling_config.get("border_thickness", 4)

    # Active window tracker
    tracking_config = config.get("tracking", {})
    tracker: ActiveWindowTracker | None = None
    if tracking_config.get("enabled", True):
        tracker = ActiveWindowTracker(
            config["platforms"],
            color,
            thickness,
            tracking_config=tracking_config,
        )

    # Window cycler (delegates overlay to tracker)
    cycler = WindowCycler(
        config["platforms"],
        cycling_config,
        tracker=tracker,
        layout_commands_config=config.get("layout_commands", {}),
    )

    # Build hotkey map
    tile_hotkeys = _resolve_tile_hotkeys(config)
    state_hotkeys = _resolve_window_state_hotkeys(config)
    hotkey_tile_all = tile_hotkeys["tile_all"]
    hotkey_tile_active = tile_hotkeys["tile_active_monitor"]
    hotkey_tile_platform = tile_hotkeys["tile_platform"]
    hotkey_minimize_all = state_hotkeys["minimize_all"]
    hotkey_restore_all = state_hotkeys["restore_all"]
    hotkey_maximize_active = state_hotkeys["maximize_active"]
    hotkey_next = config.get("hotkey_cycle_next", "f5")
    hotkey_prev = config.get("hotkey_cycle_prev", "f6")

    hotkeys = {
        1: (hotkey_tile_all, lambda: tile_tables(config_holder, cycler, mode="all")),
        2: (hotkey_tile_active, lambda: tile_tables(config_holder, cycler, mode="active_monitor")),
        3: (hotkey_tile_platform, lambda: tile_tables(config_holder, cycler, mode="platform")),
        4: (hotkey_minimize_all, lambda: minimize_all_tables(config_holder, cycler)),
        5: (hotkey_restore_all, lambda: restore_all_tables(config_holder, cycler)),
        6: (hotkey_maximize_active, lambda: maximize_active_table(config_holder, cycler)),
        7: (hotkey_next, cycler.cycle_next),
        8: (hotkey_prev, cycler.cycle_prev),
    }

    # Settings save callback
    def _on_config_saved(new_config: dict) -> None:
        config_holder[0] = new_config
        configure_logging(new_config, os.path.dirname(os.path.abspath(__file__)))
        # Update platform filters live
        cycler.update_platforms(new_config["platforms"])
        cycler.update_cycling_config(
            new_config.get("cycling", {}),
            new_config.get("layout_commands", {}),
        )
        if tracker:
            tracker.update_platforms(new_config["platforms"])
            tracker.update_tracking_config(new_config.get("tracking", {}))
        # Update tracker style live
        new_cycling = new_config.get("cycling", {})
        new_color = tuple(new_cycling.get("highlight_color", [255, 165, 0]))
        new_thickness = new_cycling.get("border_thickness", 4)
        if tracker:
            tracker.update_style(new_color, new_thickness)
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"  [{ts}] Settings saved. Grid/highlight changes applied.")
        print(f"         Hotkey changes require restart.")
        log_event(logger, logging.INFO, "app.settings_saved")

    # System tray
    listener_ref: list[HotkeyListener] = []

    def _on_exit() -> None:
        if listener_ref:
            listener_ref[0].stop()

    def _on_export_diagnostics() -> None:
        try:
            path = export_diagnostics(config_holder[0], _config_path())
            print(f"Diagnostics exported: {path}")
            log_event(logger, logging.INFO, "diagnostics.exported", path=str(path))
        except Exception as exc:
            print(f"ERROR: Failed to export diagnostics: {exc}")
            log_event(logger, logging.ERROR, "diagnostics.export_failed", error=str(exc))

    tray = SystemTray(
        on_settings=lambda: open_settings_dialog(_config_path(), _on_config_saved),
        on_tile_all=lambda: tile_tables(config_holder, cycler, mode="all"),
        on_tile_active_monitor=lambda: tile_tables(config_holder, cycler, mode="active_monitor"),
        on_tile_platform=lambda: tile_tables(config_holder, cycler, mode="platform"),
        on_minimize_all=lambda: minimize_all_tables(config_holder, cycler),
        on_restore_all=lambda: restore_all_tables(config_holder, cycler),
        on_maximize_active=lambda: maximize_active_table(config_holder, cycler),
        on_export_diagnostics=_on_export_diagnostics,
        on_exit=_on_exit,
    )

    # Open settings automatically on startup.
    open_settings_dialog(_config_path(), _on_config_saved)

    # Thread-ready hooks
    on_thread_ready = []
    if tracker:
        on_thread_ready.append(tracker.setup_on_thread)
    on_thread_ready.append(tray.setup_on_thread)

    print(f"Hotkeys:")
    print(f"  Tile all:            {hotkey_tile_all}")
    print(f"  Tile active monitor: {hotkey_tile_active}")
    print(f"  Tile platform:       {hotkey_tile_platform}")
    print(f"  Minimize all:        {hotkey_minimize_all}")
    print(f"  Restore all:         {hotkey_restore_all}")
    print(f"  Maximize active:     {hotkey_maximize_active}")
    print(f"  Cycle next:          {hotkey_next}")
    print(f"  Cycle prev:          {hotkey_prev}")
    print()
    print("Press a tile hotkey to tile detected poker tables by mode.")
    print("Press F5/F6 to cycle through tables.")
    print("Right-click tray icon for settings/exit.")
    print("Press Ctrl+C to quit.")
    print("-" * 55)

    listener = HotkeyListener(hotkeys, on_thread_ready=on_thread_ready)
    listener_ref.append(listener)
    listener.start()
    log_event(logger, logging.INFO, "app.hotkeys_started")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down.")
        log_event(logger, logging.INFO, "app.shutdown")
        cycler.dismiss()
        if tracker:
            tracker.hide()
        listener.stop()


if __name__ == "__main__":
    main()
