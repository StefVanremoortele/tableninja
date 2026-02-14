# TableNinja Opus46

A Windows-only poker table window manager that detects table windows by platform-specific rules and arranges them into a configurable grid.

## Status

This codebase started as a proof of concept and is now documented and structured for iterative product development.

## Current Features

- Global hotkeys for:
  - Tile all detected table windows
  - Tile active monitor only
  - Tile platform-filtered tables
  - Minimize all detected table windows
  - Restore all detected table windows
  - Maximize active poker table
  - Cycle to next/previous table
- Platform detection rules per poker client:
  - `window_class` matching (exact)
  - `title_pattern` matching (regex)
  - `title_contains_any` keyword matching
  - `exclude_titles` filtering
- Multi-monitor tiling:
  - Active monitor selection (`grid.monitor_indices`)
  - Grid layout (`rows`, `cols`, `padding`, `gap`)
  - Adaptive per-monitor layout mode (`grid.layout_mode = auto_per_monitor`)
  - Distribution modes (`balanced`, `fill_first`)
  - Resize modes (`resize_fill`, `move_only`, `ratio_fit`)
  - Optional per-platform monitor routing (`platforms.<name>.monitor`)
- Active table highlight overlay and focus tracking
- System tray icon with Settings / Tile Now / Exit
- CustomTkinter settings dialog with live layout preview

## Requirements

- OS: Windows 10/11 (uses Win32 APIs directly via `ctypes`)
- Python: 3.9+ recommended (3.11 preferred)
- Python package: `customtkinter`

## Quick Start

1. Open `config.json` and set platform detection rules and hotkeys.
2. Run:

```powershell
pip install customtkinter
python main.py
```

3. Use your tile hotkey (default: `ctrl+shift+t`).
4. Use cycle hotkeys (default: `f5` / `f6`).
5. Right-click tray icon for settings and exit.

## Documentation

- Architecture: `docs/ARCHITECTURE.md`
- Config reference: `docs/CONFIGURATION.md`
- Development workflow: `docs/DEVELOPMENT.md`
- Contribution conventions: `CONTRIBUTING.md`

## Repository Layout

- `main.py`: app entrypoint and orchestration
- `window_finder.py`: platform window discovery
- `tiler.py`: grid computation and window placement
- `window_cycler.py`: next/prev table focus flow
- `active_tracker.py`: foreground hook and overlay control
- `highlight_overlay.py`: transparent border overlay
- `hotkey_loop.py`: global hotkey registration and message loop
- `settings_dialog.py`: settings UI and config persistence
- `system_tray.py`: tray icon and popup menu
- `monitor_info.py`: monitor work-area discovery
- `win32_types.py`: Win32 constants, structures, and bindings

## Known Constraints

- Windows only
- Hotkey changes require app restart
- Detection quality depends on accurate title/class rules per platform

## Suggested Next Building Blocks

1. Add automated tests for placement math and rule matching.
2. Add structured logging and rotating log files.
3. Add import/export profiles for different poker setups.
4. Add packaging (`pyinstaller`) for single-exe distribution.
