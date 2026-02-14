# Changelog

## 2026-02-14

- MLCMD-01: Added command hotkeys and defaults (`hotkey_tile_all`, `hotkey_tile_active_monitor`, `hotkey_tile_platform`) with legacy `hotkey` alias compatibility.
- MLCMD-02: Implemented runtime tile mode dispatcher in `main.py` (`all`, `active_monitor`, `platform`).
- MLCMD-03: Added active-monitor and platform filtering in tiling flow, including monitor index override for active mode.
- MLCMD-04: Added tray and settings controls for tile-all, tile-active-monitor, and tile-platform commands.
- MLCMD-05: Added unit tests for command hotkey resolution and mode-based filtering behavior.
- CFGVAL-01: Added centralized schema defaults in `config_manager.py` for root, platform, grid, cycling, tracking, logging, and diagnostics config blocks.
- CFGVAL-02: Added config versioning and migration pipeline (`v1 -> v2`) with migration notes and backward-compatible hotkey alias handling.
- CFGVAL-03: Added validator with grouped, user-readable errors for hotkeys, platforms, grid, cycling, tracking, layout commands, logging, and diagnostics.
- CFGVAL-04: Integrated load/migrate/validate/normalize flow into startup and settings save path, with safe failure reporting.
- CFGVAL-05: Added config fixtures and unit tests covering valid, legacy migration, invalid input, and missing-file scenarios.
- LOGDIAG-01: Added rotating structured logging bootstrap (`logging_setup.py`) with configurable log level, file size, retention, and title redaction.
- LOGDIAG-02: Replaced key runtime print-only paths with structured events across startup, hotkeys, tray, tiling, cycler, tracker, and overlay error paths.
- LOGDIAG-03: Added diagnostics zip exporter (`diagnostics.py`) with metadata, optional config snapshot, bounded log inclusion, and size limits.
- LOGDIAG-04: Added tray command flow to export diagnostics directly from the app.
- LOGDIAG-05: Added privacy controls (`logging.redact_window_titles`) and verification tests for logging output and diagnostics redaction/limits.
- TESTHAR-01: Added detection-harness baseline helpers and wired fixture-driven discovery under `tests/`.
- TESTHAR-02: Added table-driven matcher tests for PokerStars/GG/Unibet rule behavior.
- TESTHAR-03: Added anonymized real-world style detection fixture set (`tests/fixtures/detection_rule_cases.json`).
- TESTHAR-04: Added false-positive regression scenarios and disabled-platform handling checks.
- TESTHAR-05: Documented detection test commands and maintenance workflow in `docs/DEVELOPMENT.md`.
- CYCLUX-01: Extended cycling schema/defaults/validation with `wrap`, `skip_minimized`, and `scope` fields.
- CYCLUX-02: Implemented no-wrap boundary behavior and minimized-window skipping in `WindowCycler`.
- CYCLUX-03: Implemented cycling scopes (`all`, `platform`, `current_monitor`) with monitor-aware filtering.
- CYCLUX-04: Improved cycling feedback to include position, platform, and active scope in each cycle message.
- CYCLUX-05: Added settings controls for cycling scope/wrap/skip-minimized and new behavior tests (`test_005_better_cycling_ux.py`).
- FOCUSGUARD-01: Added tracking schema fields `focus_guard_mode` and `focus_allowlist` with defaults and validation.
- FOCUSGUARD-02: Implemented strict/normal/relaxed focus guard decision matrix in `ActiveWindowTracker`.
- FOCUSGUARD-03: Implemented allowlist matching helpers for title/class/process and bare-token matching.
- FOCUSGUARD-04: Added settings UI controls for focus mode and allowlist editing, and wired live tracker updates.
- FOCUSGUARD-05: Added focus-guard policy tests and tracker decision telemetry logging.
- GOV-01: Aligned repository structure with constitution by moving all TODO checklist files from `tasks/` into `specs/`.
- GOV-02: Updated all `Task Checklist:` references in plan files to point to `specs/<NNN-...-tasks.md>`.
- GOV-03: Re-validated full test suite after governance path updates to ensure no behavior regressions.
