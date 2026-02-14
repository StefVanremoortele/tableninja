# Better Cycling UX Plan

Feature Tag: CYCLUX
Spec: `specs/005-better-cycling-ux.md`
Task Checklist: `specs/005-better-cycling-ux-tasks.md`

## Implementation Plan

1. Config model updates
- Add `cycling.wrap`, `cycling.skip_minimized`, `cycling.scope` fields.
- Add defaults and backward-compatible behavior.

2. Cycler logic enhancements
- Update `WindowCycler._refresh_windows` to filter by scope.
- Add optional skip-minimized filtering using `IsIconic`.
- Implement non-wrap mode end-state behavior.

3. Feedback improvements
- Extend cycle print/log text with platform and position details.
- Optional small overlay label for index and scope.

4. Settings integration
- Add toggles in `settings_dialog.py` for new cycling options.

5. Validation and tests
- Add logic tests for wrap/no-wrap and filtered list progression.

## Risks and Mitigations
- Risk: complex state during rapid hotkey presses.
- Mitigation: keep cycler state transitions explicit and deterministic.

## Deliverables
- Updated cycling config and settings UI
- Enhanced `WindowCycler` behavior
- Tests for sequence behavior

## Understanding Estimation (After Planning)
- 9/10

## Execution Estimation (After Implementation)
- comprehension: 10/10
- quality: 9/10


