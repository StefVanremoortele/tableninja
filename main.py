from __future__ import annotations

import ctypes
import json
import os
import sys
import time
from datetime import datetime

from window_finder import find_poker_tables
from monitor_info import get_monitors
from tiler import compute_placements, apply_placements
from hotkey_loop import HotkeyListener
from window_cycler import WindowCycler
from active_tracker import ActiveWindowTracker
from system_tray import SystemTray
from settings_dialog import open_settings_dialog

CONFIG_FILE = "config.json"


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
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def tile_tables(config_holder: list[dict], cycler: WindowCycler) -> None:
    """Find poker tables, compute layout, move windows."""
    config = config_holder[0]
    ts = datetime.now().strftime("%H:%M:%S")

    # Dismiss any active cycling state
    cycler.dismiss()

    tables = find_poker_tables(config["platforms"])

    if not tables:
        print(f"  [{ts}] No poker tables found.")
        return

    monitors = get_monitors()
    if not monitors:
        print(f"  [{ts}] No monitors detected.")
        return

    print(f"  [{ts}] Found {len(tables)} table(s) across {len(monitors)} monitor(s):")
    for t in tables:
        print(f"         - [{t.platform}] {t.title}")

    placements = compute_placements(tables, monitors, config.get("grid", {}), platforms=config.get("platforms"))
    apply_placements(placements)
    print(f"  [{ts}] Tiled {len(placements)} window(s).")

    # Store tile order so cycling follows visual grid order
    cycler.set_tile_order([p.hwnd for p in placements])


def main() -> None:
    _set_dpi_aware()
    config = load_config()
    config_holder: list[dict] = [config]

    print("=" * 55)
    print("  TableNinja Window Manager")
    print("=" * 55)
    print()

    monitors = get_monitors()
    print(f"Monitors detected: {len(monitors)}")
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
        tracker = ActiveWindowTracker(config["platforms"], color, thickness)

    # Window cycler (delegates overlay to tracker)
    cycler = WindowCycler(config["platforms"], cycling_config, tracker=tracker)

    # Build hotkey map
    hotkey_tile = config.get("hotkey", "ctrl+shift+t")
    hotkey_next = config.get("hotkey_cycle_next", "f5")
    hotkey_prev = config.get("hotkey_cycle_prev", "f6")

    hotkeys = {
        1: (hotkey_tile, lambda: tile_tables(config_holder, cycler)),
        2: (hotkey_next, cycler.cycle_next),
        3: (hotkey_prev, cycler.cycle_prev),
    }

    # Settings save callback
    def _on_config_saved(new_config: dict) -> None:
        config_holder[0] = new_config
        # Update platform filters live
        cycler.update_platforms(new_config["platforms"])
        if tracker:
            tracker.update_platforms(new_config["platforms"])
        # Update tracker style live
        new_cycling = new_config.get("cycling", {})
        new_color = tuple(new_cycling.get("highlight_color", [255, 165, 0]))
        new_thickness = new_cycling.get("border_thickness", 4)
        if tracker:
            tracker.update_style(new_color, new_thickness)
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"  [{ts}] Settings saved. Grid/highlight changes applied.")
        print(f"         Hotkey changes require restart.")

    # System tray
    listener_ref: list[HotkeyListener] = []

    def _on_exit() -> None:
        if listener_ref:
            listener_ref[0].stop()

    tray = SystemTray(
        on_settings=lambda: open_settings_dialog(_config_path(), _on_config_saved),
        on_tile=lambda: tile_tables(config_holder, cycler),
        on_exit=_on_exit,
    )

    # Thread-ready hooks
    on_thread_ready = []
    if tracker:
        on_thread_ready.append(tracker.setup_on_thread)
    on_thread_ready.append(tray.setup_on_thread)

    print(f"Hotkeys:")
    print(f"  Tile:       {hotkey_tile}")
    print(f"  Cycle next: {hotkey_next}")
    print(f"  Cycle prev: {hotkey_prev}")
    print()
    print("Press the hotkey to tile detected poker tables.")
    print("Press F5/F6 to cycle through tables.")
    print("Right-click tray icon for settings/exit.")
    print("Press Ctrl+C to quit.")
    print("-" * 55)

    listener = HotkeyListener(hotkeys, on_thread_ready=on_thread_ready)
    listener_ref.append(listener)
    listener.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down.")
        cycler.dismiss()
        if tracker:
            tracker.hide()
        listener.stop()


if __name__ == "__main__":
    main()
