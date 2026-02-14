# Detection Rule Testing Harness Spec

Feature Tag: TESTHAR

## Problem
Platform detection logic is critical and currently not protected by tests, making regressions likely when adding new platforms or rules.

## Goals
- Add repeatable tests for detection matching.
- Cover edge cases for title/class/exclusion behavior.
- Add fixture-driven scenarios from real captured titles.

## Non-Goals
- Full UI automation.
- Integration tests against live poker clients.

## Scope
- Unit tests for `_matches_platform` and helper behavior.
- Pure tests for sorting/filtering expectations.
- Optional fixtures file for real-world examples.

## Acceptance Criteria
- Tests cover all configured platforms and common false positives.
- CI/local run can validate detection behavior quickly.
- New platform rule changes require test updates.
