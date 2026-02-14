# Multi-Layout Commands Plan

Feature Tag: MLCMD
Spec: `specs/001-multi-layout-commands.md`
Task Checklist: `specs/001-multi-layout-commands-tasks.md`

## Implementation Plan

1. Command model and config
- Add new hotkey keys: `hotkey_tile_all`, `hotkey_tile_active_monitor`, `hotkey_tile_platform`.
- Add optional `layout_commands.platform_filter` and defaults.
- Preserve legacy `hotkey` as alias to `hotkey_tile_all` for compatibility.

2. Runtime command dispatcher
- Add a dispatcher in `main.py` to call specific tile modes.
- Refactor tiling flow to accept optional filters:
- `target_monitor_index`
- `platform_keys`

3. Tiler integration
- Reuse `compute_placements` with pre-filtered window list.
- For active monitor mode, detect current foreground monitor and restrict candidates.

4. Tray and settings integration
- Add tray commands for each mode.
- Add settings controls for command hotkeys and platform filter selection.

5. Validation and tests
- Add tests for command dispatch and filter logic.
- Verify no regression for current tile-all behavior.

## Risks and Mitigations
- Risk: user confusion when commands overlap.
- Mitigation: clear naming in settings and tray with concise descriptions.

## Deliverables
- Updated config and hotkey mapping
- Command dispatch + filter-aware tiling
- Tray/settings controls and logic tests


