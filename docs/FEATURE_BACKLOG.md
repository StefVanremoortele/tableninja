# Feature Backlog Ideas

This backlog is aligned with the current architecture (`window_finder`, `tiler`, `window_cycler`, `active_tracker`, tray/settings flow).

## P1: High-impact next steps

1. Config schema validation and safe defaults
- Validate `config.json` on startup.
- Show exact validation errors and fallback behavior.
- Add versioned config migrations.

2. Layout profiles + quick switching
- Save/load named profiles (cash, MTT, heads-up, review).
- Add hotkeys and tray commands for profile switch.
- Keep per-platform monitor overrides inside profile.

3. Detection rule testing harness
- Unit tests for title/class matching logic.
- Fixture-based tests with real captured window titles.
- Prevent regressions when adding new poker clients.

4. Robust logging and diagnostics
- Structured log file with rotating retention.
- Capture: detected windows, placement decisions, hook events, hotkey errors.
- “Export diagnostics” action in tray menu.

5. Packaging and startup integration
- PyInstaller single-exe build.
- Optional “start with Windows”.
- App version shown in tray/about dialog.

## P2: Product quality features

1. Smart tiling strategies
- Strategy modes: prioritize active tables, stack by site, stake-based grouping.
- Optional reserved slot for currently focused table.

2. Multi-layout hotkeys
- Separate hotkeys for `tile_all`, `tile_active_monitor`, `tile_by_platform`.
- Quick split: e.g. PokerStars left monitor, GG/Unibet right monitor.

3. Better cycling UX
- OSD showing current table index/site/stake.
- Optional wrap toggle and “skip minimized” behavior.
- Cycle only within current platform/filter.

4. Safer focus guard
- Configurable aggressiveness for focus-lock behavior.
- Whitelist allowed focus-stealing windows (e.g. auth dialogs).

5. Session persistence
- Save window positions per profile.
- Restore last-known layout at startup.

## P3: Advanced ideas

1. Plugin-style platform adapters
- Move platform detection into adapter modules.
- Allow adding new sites without core code edits.

2. Rule builder UI
- Non-technical UI to create detection rules.
- Live preview of matched windows before saving.

3. Table metadata extraction
- Parse stakes/blinds/tournament info from title text.
- Use metadata for routing/layout strategy.

4. Local metrics dashboard
- Session stats: tables detected, tilings run, focus corrections.
- Graphs in a lightweight local webview.

## Suggested implementation order

1. Config validation + migrations.
2. Tests for matcher/tiler.
3. Logging/diagnostics.
4. Profiles + quick-switch hotkeys.
5. Packaging/startup.
