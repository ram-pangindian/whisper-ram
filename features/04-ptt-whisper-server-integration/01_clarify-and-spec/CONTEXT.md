# 01_clarify-and-spec - clarify requirements and write spec

One job: ask clarifying questions with concrete recommendations, then turn the user's answers into an unambiguous feature specification.

## Inputs
- Working (this run): `../CONTEXT.md`
- Reference (every run): `../../../_shared/tech-stack.md`
- Reference (every run): `../../../_shared/agile-rituals.md`

Do NOT load: other features, `src/`, `tests/`, or downstream stage contracts.

## Process
1. Read the feature request and `../CONTEXT.md`. If the feature title or request is missing, stop and ask the user.
2. **Clarification pass (required before writing `spec.md`):** Identify open questions on scope, user behavior, hotkeys/tray/output behavior, edge cases, and failure handling. Present every question to the user with a **concrete recommendation** and brief rationale. Save the Q&A to `output/clarifications.md` once answered.
3. Do NOT write `spec.md` until the user has answered the clarifying questions.
4. Draft `output/spec.md` with: Goal, User Stories / Behavior, Acceptance Criteria (testable), Non-Goals, and Constraints.
5. Update `../CONTEXT.md` frontmatter `status:` to `spec` and run `py -I _tools/index.py features`.

## Outputs
- `clarifications.md` -> `output/`
- `spec.md` -> `output/`

## Check
The user answers all clarifying questions (accepting or overriding recommendations) before `spec.md` is written, then reviews and approves `output/spec.md` (editing in place if needed). Do not start `02_design` until `spec.md` is approved.
