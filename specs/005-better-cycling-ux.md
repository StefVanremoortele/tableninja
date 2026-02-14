# Better Cycling UX Spec

Feature Tag: CYCLUX

## Problem
Current cycling behavior is functional but limited. Users need stronger control and clearer feedback during multi-table sessions.

## Goals
- Improve cycling feedback and filtering options.
- Add behavior toggles for wrap and minimized windows.
- Support cycling scopes (all/platform/current monitor).

## Non-Goals
- Full visual redesign of settings UI.
- OCR-based table metadata in first pass.

## Scope
- Extend cycling config section.
- Extend `WindowCycler` selection and ordering logic.
- Add optional on-screen status text with site/index context.

## Acceptance Criteria
- Users can toggle wrap and skip-minimized behavior.
- Users can cycle within selected scope.
- Feedback clearly shows current target in sequence.
