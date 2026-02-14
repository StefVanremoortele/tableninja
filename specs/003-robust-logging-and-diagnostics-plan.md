# Robust Logging and Diagnostics Plan

Feature Tag: LOGDIAG
Spec: `specs/003-robust-logging-and-diagnostics.md`
Task Checklist: `specs/003-robust-logging-and-diagnostics-tasks.md`

## Implementation Plan

1. Logging foundation
- Add `logging_setup.py` with rotating file handler.
- Standardize log format: timestamp, level, module, event, details.
- Route current `print` calls through logger helpers incrementally.

2. Event instrumentation
- Add event logs for: startup, hotkey register/unregister, table detection count, placement decisions, cycle actions, tracker focus lock decisions.
- Add warning/error logging for Win32 failures and invalid config.

3. Diagnostics exporter
- Add `diagnostics.py` to create timestamped zip package.
- Include: recent log files, `config.json` (optionally sanitized), app/runtime metadata.
- Add tray command `Export Diagnostics` in `system_tray.py`.

4. Reliability and privacy controls
- Add config option to redact sensitive title text in logs/export.
- Enforce max export size and bounded history.

5. Tests and manual verification
- Test log file creation and rotation behavior.
- Test diagnostics zip content and tray trigger flow.

## Risks and Mitigations
- Risk: too verbose logs hurt performance.
- Mitigation: structured levels and sampling for high-frequency events.

## Deliverables
- `logging_setup.py`, `diagnostics.py`
- Updated modules with structured logging calls
- Tray integration for export action


