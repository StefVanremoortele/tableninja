# Config Validation and Migration Plan

Feature Tag: CFGVAL
Spec: `specs/002-config-validation-and-migration.md`
Task Checklist: `specs/002-config-validation-and-migration-tasks.md`

## Implementation Plan

1. Define schema model and defaults
- Create canonical default config structure in one module.
- Define per-field types and allowed ranges/options.

2. Add migration pipeline
- Add `config_version` to config root.
- Implement sequential migration functions (`v1 -> v2 -> ...`).
- Ensure migrations are idempotent.

3. Add validator
- Validate root keys and nested sections (`platforms`, `grid`, `cycling`, `tracking`, hotkeys).
- Validate value domains (monitor indices, RGB ranges, positive sizes, known distributions).
- Collect and return grouped error messages.

4. Integrate in startup and settings save path
- In `main.py`, load -> migrate -> validate -> normalize.
- On successful migration, write back upgraded config.
- On validation failure, print actionable errors and exit safely.

5. Add tests
- Good config pass tests.
- Broken config fail tests with specific messages.
- Migration tests with old snapshots.

## Risks and Mitigations
- Risk: strict validator breaks existing user configs.
- Mitigation: start permissive, warn where possible, fail only on unsafe values.

## Deliverables
- `config_manager.py`
- Updated `main.py` and settings save integration
- Test module with config fixtures


