# Configuration Reference

`config.json` controls hotkeys, command modes, window detection, tiling, cycling visuals, tracking behavior, logging, and diagnostics.

## Root Keys

- `config_version`: schema version used by migrations
- `hotkey`: legacy alias for `hotkey_tile_all`
- `hotkey_tile_all`: tile all detected tables
- `hotkey_tile_active_monitor`: tile only tables on the active monitor
- `hotkey_tile_platform`: tile only tables that match `layout_commands.platform_filter`
- `hotkey_minimize_all`: minimize all detected tables
- `hotkey_restore_all`: restore all detected tables
- `hotkey_maximize_active`: maximize foreground table if it is a detected poker table
- `hotkey_cycle_next`: cycle forward hotkey
- `hotkey_cycle_prev`: cycle backward hotkey
- `layout_commands`: command-mode settings
- `platforms`: platform detection and routing config
- `grid`: layout and monitor distribution settings
- `cycling`: highlight style settings
- `tracking`: active window tracking settings
- `logging`: file logging settings
- `diagnostics`: diagnostics export settings

## Hotkeys

Supported modifiers:
- `ctrl`
- `shift`
- `alt`

Supported keys:
- `a` to `z`
- `0` to `9`
- `f1` to `f12`

Example:

```json
"hotkey_tile_all": "ctrl+shift+t",
"hotkey_tile_active_monitor": "ctrl+shift+a",
"hotkey_tile_platform": "ctrl+shift+p",
"hotkey_minimize_all": "ctrl+shift+m",
"hotkey_restore_all": "ctrl+shift+r",
"hotkey_maximize_active": "ctrl+shift+x"
```

`hotkey` is still read/written for backward compatibility and mirrors `hotkey_tile_all`.

## Layout Commands

```json
"layout_commands": {
  "platform_filter": ["pokerstars"]
}
```

- `platform_filter`: list of platform keys used by `hotkey_tile_platform` and tray platform tile action
- If empty or invalid, runtime falls back to all configured platforms

## Platforms

Each platform entry has this shape:

```json
"platform_name": {
  "enabled": true,
  "monitor": null,
  "detection": {
    "window_class": "OptionalExactClass",
    "title_pattern": "OptionalRegex",
    "title_contains_any": ["keyword1", "keyword2"],
    "exclude_titles": ["Lobby", "Cashier"]
  }
}
```

Rules:
- If `window_class` is set, class match is required.
- If `window_class` is not set, positive title matching is required from `title_pattern` and/or `title_contains_any`.
- `title_pattern` uses Python regex matching.
- `title_contains_any` matches if at least one keyword appears in the title.
- `exclude_titles` always filters out matching titles.
- At least one positive matcher (`window_class` OR `title_pattern` OR `title_contains_any`) must be effective.

### `monitor`

- `null`: use global grid distribution rules
- integer monitor index: force that platform's windows to that physical monitor

Monitor indices come from `monitor_info.get_monitors()`, sorted left-to-right.

## Grid

```json
"grid": {
  "padding": 0,
  "gap": 0,
  "monitor_indices": [0],
  "distribution": "fill_first",
  "layout_mode": "fixed",
  "auto_window_size_policy": "ignore_fixed_size",
  "resize_mode": "resize_fill",
  "per_monitor": {
    "cols": 2,
    "rows": 2
  },
  "window_size": null
}
```

- `padding`: inner margin inside each active monitor
- `gap`: spacing between grid cells
- `monitor_indices`: active monitors for non-overridden windows
- `distribution`: choose `balanced` (round-robin) or `fill_first` (pack monitor-by-monitor)
- `layout_mode`:
- `fixed`: use configured `per_monitor.cols/rows` logic
- `auto_per_monitor`: compute the best grid shape per monitor based on current table counts and aspect-fit scoring
- `auto_window_size_policy`:
- `ignore_fixed_size`: auto mode ignores `window_size` and uses computed cell sizing
- `honor_fixed_size`: auto mode still applies fixed `window_size` when placing
- `disable_auto_if_set`: if `window_size` is configured, auto mode is bypassed and fixed grid logic is used
- `resize_mode`:
- `resize_fill`: fill each grid cell (legacy behavior)
- `move_only`: keep each window size and only move it to the cell anchor (clamped to monitor bounds)
- `ratio_fit`: resize to fit the cell while preserving the current window aspect ratio
- `per_monitor.cols` / `per_monitor.rows`: both > 0 means fixed grid; if one is 0/missing the other dimension is auto-calculated; both 0/missing means full auto
- `window_size`: use `null` to fill grid cell size, or `{ "width": int, "height": int }` for fixed placement size

## Cycling

```json
"cycling": {
  "highlight_color": [96, 0, 255],
  "border_thickness": 8,
  "auto_dismiss_ms": 3000,
  "wrap": true,
  "skip_minimized": false,
  "scope": "all"
}
```

- `highlight_color`: RGB array `[r, g, b]`
- `border_thickness`: overlay border thickness in pixels
- `auto_dismiss_ms`: currently not applied by active tracking/cycling flow (reserved for future behavior)
- `wrap`: if `false`, cycling stops at first/last table instead of wrapping around
- `skip_minimized`: if `true`, minimized table windows are excluded from cycling
- `scope`: cycling filter mode: `all`, `platform`, or `current_monitor`

## Tracking

```json
"tracking": {
  "enabled": true,
  "focus_guard_mode": "strict",
  "focus_allowlist": []
}
```

- `true`: installs active-window hooks and manages overlay/focus lock
- `false`: disables tracking and overlay behavior tied to hook events
- `focus_guard_mode`: one of `strict`, `normal`, `relaxed`
- `focus_allowlist`: list of allowlist tokens for non-user focus switches
- Token formats supported:
- `title:<substring>`
- `class:<substring>`
- `process:<substring>`
- bare token (matches title/class/process)

## Logging

```json
"logging": {
  "enabled": true,
  "directory": "logs",
  "level": "INFO",
  "max_file_bytes": 1048576,
  "backup_count": 5,
  "redact_window_titles": false
}
```

- `enabled`: toggles structured logging
- `directory`: relative log directory
- `level`: standard Python logging level (`DEBUG`, `INFO`, etc.)
- `max_file_bytes`: rotating file max size
- `backup_count`: number of rotated files to keep
- `redact_window_titles`: redacts window titles in logs/diagnostics exports

## Diagnostics

```json
"diagnostics": {
  "directory": "diagnostics",
  "include_config": true,
  "max_logs": 5,
  "max_total_bytes": 10485760
}
```

- `directory`: relative export directory
- `include_config`: include config snapshot in diagnostics zip
- `max_logs`: maximum recent log files to include
- `max_total_bytes`: max combined bytes for included config/log payloads

## Validation Tips

1. Verify regexes in `title_pattern` are valid Python regex expressions.
2. Keep `exclude_titles` broad enough to remove lobby/cashier windows.
3. Confirm monitor indices after changing monitor arrangement in Windows.
4. Restart app after hotkey changes.
