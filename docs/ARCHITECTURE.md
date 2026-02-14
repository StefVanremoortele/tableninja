# Architecture

## Runtime Flow

1. `main.py` loads `config.json` and enables DPI awareness.
2. It creates runtime components:
`ActiveWindowTracker` (optional, controlled by `tracking.enabled`), `WindowCycler`, `SystemTray`, and `HotkeyListener`.
3. `HotkeyListener` runs a Win32 message loop on a background thread.
4. Hotkeys dispatch callbacks for tile / next / previous actions.

## Core Components

- `window_finder.py`: enumerates top-level windows with `EnumWindows`, applies platform rules, returns `PokerWindow` records.
- `tiler.py`: chooses active monitors, distributes windows (`balanced` or `fill_first`), computes placements, and applies `SetWindowPos`.
- `window_cycler.py`: refreshes table list, manages next/prev index, foregrounds target, and coordinates focus lock.
- `active_tracker.py`: installs foreground/move-size WinEvent hooks, drives overlay visibility, and counters programmatic focus stealing.
- `highlight_overlay.py`: creates transparent topmost overlay and paints border strips around target windows.
- `hotkey_loop.py`: registers global hotkeys and dispatches callbacks from a `GetMessageW` loop.
- `system_tray.py`: creates hidden tray host window/icon and handles menu commands.
- `settings_dialog.py`: runs Tkinter settings UI and persists config changes.
- `monitor_info.py`: returns monitor work areas sorted left-to-right for stable indexing.
- `win32_types.py`: central place for Win32 ctypes structs, constants, and function signatures.

## Data and Control Boundaries

- Config source of truth: `config.json`
- Tiling state source of truth: discovered windows at action time
- Cycling order source of truth: last tile placement order
- Overlay lifecycle source of truth: foreground event hook state

## Threading Model

- Main thread: process lifetime loop (`sleep`)
- Hotkey/message thread: Win32 message pump, hotkey callbacks, tracker hook registration, tray setup.
- Settings dialog thread: spawned when opening settings, writes config, invokes save callback.

## Extension Points

1. Add new platform under `config.json -> platforms` detection rules.
2. Extend `window_finder._matches_platform` for advanced matchers.
3. Extend `tiler.compute_placements` for custom layout strategies.
4. Add new commands through `hotkey_loop` + tray menu integration.
5. Add persistence abstractions around config if profile support is needed.
