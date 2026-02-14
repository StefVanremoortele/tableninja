# Contributing

## Git Workflow

1. Create branches from `main`:
- `feature/<short-name>`
- `fix/<short-name>`
- `chore/<short-name>`
2. Keep commits focused and atomic.
3. Open pull requests with:
- clear behavior change summary
- manual test notes
- config-impact notes (if any)

## Commit Message Style

Use imperative, short subject lines.

Examples:
- `Add monitor override handling for new platform`
- `Fix regex fallback when title_pattern is empty`
- `Document hotkey and config workflow`

## Pre-PR Checklist

1. App starts and hotkeys register.
2. Tiling works with current `config.json`.
3. Cycling and highlight behavior still works.
4. Docs are updated for any user-facing config or workflow changes.
