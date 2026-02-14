# Configuration Reference

`config.json` controls hotkeys, window detection, tiling, cycling visuals, and tracking behavior.

## Root Keys

- `hotkey`: global hotkey to tile all detected tables
- `hotkey_cycle_next`: cycle forward hotkey
- `hotkey_cycle_prev`: cycle backward hotkey
- `platforms`: platform detection and routing config
- `grid`: layout and monitor distribution settings
- `cycling`: highlight style settings
- `tracking`: active window tracking settings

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
"hotkey": "ctrl+shift+t"
```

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
- `per_monitor.cols` / `per_monitor.rows`: both > 0 means fixed grid; if one is 0/missing the other dimension is auto-calculated; both 0/missing means full auto
- `window_size`: use `null` to fill grid cell size, or `{ "width": int, "height": int }` for fixed placement size

## Cycling

```json
"cycling": {
  "highlight_color": [96, 0, 255],
  "border_thickness": 8,
  "auto_dismiss_ms": 3000
}
```

- `highlight_color`: RGB array `[r, g, b]`
- `border_thickness`: overlay border thickness in pixels
- `auto_dismiss_ms`: currently not applied by active tracking/cycling flow (reserved for future behavior)

## Tracking

```json
"tracking": {
  "enabled": true
}
```

- `true`: installs active-window hooks and manages overlay/focus lock
- `false`: disables tracking and overlay behavior tied to hook events

## Validation Tips

1. Verify regexes in `title_pattern` are valid Python regex expressions.
2. Keep `exclude_titles` broad enough to remove lobby/cashier windows.
3. Confirm monitor indices after changing monitor arrangement in Windows.
4. Restart app after hotkey changes.
