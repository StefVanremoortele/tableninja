# Development

## Local Run

```powershell
python main.py
```

## Recommended Environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install customtkinter
python --version
```

Required dependency: `customtkinter`.

## Manual Smoke Checklist

1. Start app and confirm hotkeys register successfully.
2. Trigger tile hotkey and verify expected table detection.
3. Verify monitor routing (`platform.monitor`) and grid behavior.
4. Cycle next/prev and confirm focus + overlay behavior.
5. Open settings from tray, save changes, verify live updates.

## Test Commands

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Detection-rule-only run:

```powershell
python -m unittest tests/test_004_detection_rule_harness.py -v
```

Focused new-feature runs:

```powershell
python -m unittest tests/test_007_window_state_commands.py -v
python -m unittest tests/test_tiler_resize_modes.py -v
python -m unittest tests/test_tiler_auto_layout.py -v
```

## Updating Detection Tests For New Platforms

1. Add platform detection config + example cases to `tests/fixtures/detection_rule_cases.json`.
2. Add at least one positive match case and one false-positive case for the new platform.
3. Run `tests/test_004_detection_rule_harness.py` and verify all cases pass.
4. If detection logic changes, update both fixtures and table-driven expectations in `tests/test_004_detection_rule_harness.py`.

## Code Quality Baseline (Suggested)

- Add unit tests for `window_finder._matches_platform`.
- Add unit tests for `tiler.compute_placements`.
- Add static checks (`ruff`, `mypy`) once packaging decisions are made.
- Add logging abstraction instead of raw `print` statements.

## Packaging Baseline (Suggested)

1. Add app versioning (`__version__` or package metadata).
2. Add build script for single-file executable (`pyinstaller`).
3. Add release checklist (smoke tests + config migration checks).

## Near-Term Building Blocks

1. Config schema validation and migration strategy.
2. Table grouping by stake/type/site profile.
3. Session persistence (restore last known layout profiles).
4. Crash-safe logging and diagnostics collection.
