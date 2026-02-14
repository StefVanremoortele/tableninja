# Robust Logging and Diagnostics Spec

Feature Tag: LOGDIAG

## Problem
Runtime behavior is currently only visible through console prints. Diagnosing hotkey registration issues, focus events, and tiling decisions is difficult.

## Goals
- Introduce structured logs with file rotation.
- Capture key runtime events with context.
- Add one-click diagnostics export from tray.

## Non-Goals
- Remote telemetry.
- Cloud log shipping.

## Scope
- Add logging bootstrap module and per-component logger usage.
- Add diagnostics export command in tray menu.
- Include app version, config snapshot, and recent logs in export bundle.

## Acceptance Criteria
- Logs are written to a predictable location and rotate.
- Major actions/errors are logged with enough context to debug.
- User can export diagnostics from tray menu.
