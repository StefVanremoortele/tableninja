# Config Validation and Migration Spec

Feature Tag: CFGVAL

## Problem
`config.json` is loaded directly without schema validation or versioned migration. Invalid or old config values can break startup or produce undefined behavior.

## Goals
- Validate the full config at startup.
- Apply safe defaults for optional values.
- Add config versioning and migration steps.
- Surface human-readable validation errors.

## Non-Goals
- Replacing JSON with another format.
- Full plugin configuration support.

## Scope
- Add `config_manager.py` with validate/migrate helpers.
- Integrate validation in `main.py` before runtime components are created.
- Persist migrated config back to disk when changes are applied.

## Acceptance Criteria
- Invalid config produces clear errors and does not crash unpredictably.
- Old config versions are upgraded to current schema.
- Existing valid config keeps behavior unchanged.
- Unit tests cover validator and migration paths.
