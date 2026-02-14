# Detection Rule Testing Harness Plan

Feature Tag: TESTHAR
Spec: `specs/004-detection-rule-testing-harness.md`
Task Checklist: `specs/004-detection-rule-testing-harness-tasks.md`

## Implementation Plan

1. Test framework baseline
- Add `tests/` structure and standard runner (pytest).
- Add fixture loading helpers for config fragments.

2. Matcher unit tests
- Create direct tests for `window_finder._matches_platform` using table-driven cases.
- Cover: class-only matching, regex matching, keyword matching, exclusions, disabled platform handling.

3. Regression fixtures
- Add captured title fixture sets for PokerStars/GG/Unibet.
- Add false-positive fixture cases (lobby, cashier, dialogs).

4. CI readiness
- Add test command to docs and optional CI workflow later.

5. Maintenance guide
- Document how to add detection tests when new platform rules are introduced.

## Risks and Mitigations
- Risk: tests depend on private/live data.
- Mitigation: use anonymized static fixtures only.

## Deliverables
- `tests/` modules for detection rules
- Fixture data files
- Development docs update for running tests

## Understanding Estimation (After Planning)
- 9/10

## Understanding Estimation (After Execution)
- 10/10


