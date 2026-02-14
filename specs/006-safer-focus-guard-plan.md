# Safer Focus Guard Plan

Feature Tag: FOCUSGUARD
Spec: `specs/006-safer-focus-guard.md`
Task Checklist: `specs/006-safer-focus-guard-tasks.md`

## Implementation Plan

1. Config extensions
- Add `tracking.focus_guard_mode` with values: `strict`, `normal`, `relaxed`.
- Add `tracking.focus_allowlist` with pattern entries.

2. Decision matrix in tracker
- Define clear policy table for each mode:
- when to reclaim focus
- when to transfer lock
- when to release lock
- Add allowlist checks before forced refocus.

3. Matching helpers
- Add helper to evaluate allowlist against active window title/class/process name where available.

4. Settings UI updates
- Add mode selector and allowlist editor controls.

5. Tests and telemetry
- Add unit tests for policy decisions with mocked foreground events.
- Log guard decisions for auditability.

## Risks and Mitigations
- Risk: regressions in focus behavior under edge-case client popups.
- Mitigation: mode defaults to existing behavior and include safe rollback toggle.

## Deliverables
- Updated tracker policy implementation
- New config/settings fields
- Tests for decision matrix

## Understanding Estimation (After Planning)
- 9/10

## Execution Estimation (After Implementation)
- comprehension: 10/10
- quality: 9/10


