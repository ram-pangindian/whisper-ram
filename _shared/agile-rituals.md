# Agile Rituals & Gate Rules

How each human and automated gate works across every feature.

## Gate 1: Clarifying Questions Before Spec (`01_clarify-and-spec`)
- Before drafting `spec.md`, the agent MUST ask clarifying questions to resolve ambiguity (scope, UX/hotkey behavior, edge cases, file paths, failure handling).
- **Every clarifying question MUST include a concrete recommendation** (and a brief reason why) so the user can quickly accept defaults or override them.
- Do not write `spec.md` until the user answers the clarifying questions.
- After writing `spec.md`, stop and let the user review/edit it before moving to `02_design`.

## Gate 2: Design Approval Before Coding (`02_design`)
- Produce a concise, concrete `design.md` covering module/file changes, interfaces/data flow, threading/lifecycle behavior, edge cases, and the automated test plan.
- **Hard stop:** No production code or test code in `src/` or `tests/` may be written until the user explicitly approves `design.md`.

## Gate 3: Automated Tests Before Closing (`04_verify`)
- Run the full automated `pytest` suite using `.venv`.
- Write `04_verify/output/check.md` where the **first line** is strictly `pass` or `fail: <short reason>`, followed by the exact command run and test summary.
- If `check.md` starts with `fail:`, stop and return to `03_implement` to fix the issue. Never close a feature with failing or skipped-due-to-broken tests.

## Ship & Retro (`05_release-and-retro`)
- **Release notes:** Add a concise bullet under `## Unreleased` (or the target version) in `CHANGELOG.md`.
- **Retro (`retro.md`):** Keep it short and actionable:
  1. What went well
  2. What caused friction or rework
  3. Concrete adjustment for the next feature (update `_shared/` or `_templates/` if warranted)
