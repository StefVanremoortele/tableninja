# Safer Focus Guard Spec

Feature Tag: FOCUSGUARD

## Problem
Current focus lock behavior can be too strict or too loose depending on client behavior and user preference.

## Goals
- Provide configurable focus guard aggressiveness modes.
- Add whitelist support for allowed focus steals.
- Reduce accidental focus fighting while preserving protection.

## Non-Goals
- Full policy engine with scripting language.
- Kernel-level input hooks.

## Scope
- Add focus guard settings to config and settings UI.
- Update `ActiveWindowTracker` decision logic based on mode.
- Add allowlist matching for process/window title patterns.

## Acceptance Criteria
- User can select `strict`, `normal`, or `relaxed` behavior.
- Allowed system/dialog windows can receive focus without forced refocus.
- Strict mode keeps current protective behavior.
