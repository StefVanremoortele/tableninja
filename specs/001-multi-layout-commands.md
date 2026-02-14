# Multi-Layout Commands Spec

Feature Tag: MLCMD

## Problem
Users currently trigger one global tiling action. Advanced sessions need targeted commands to tile by context without changing config repeatedly.

## Goals
- Support multiple tiling commands from hotkeys and tray.
- Add command modes:
- tile all detected tables
- tile only tables on active monitor
- tile by selected platform group
- Keep command behavior deterministic and discoverable.

## Non-Goals
- Dynamic AI-based layout selection.
- Full profile system in this feature.

## Scope
- Extend config with command-specific hotkeys and mode settings.
- Add tiling command dispatcher in runtime.
- Add tray menu entries for each command mode.

## Acceptance Criteria
- Each command can be triggered independently.
- Active-monitor command only re-tiles relevant windows.
- Platform command uses configured platform filter reliably.
- Existing tile-all flow remains backward compatible.
