# 02_design - design architecture and test plan

One job: translate the approved spec into a concrete technical design and automated test plan for user approval before any coding begins.

## Inputs
- Working (this run): `../01_clarify-and-spec/output/spec.md`
- Reference (every run): `../../../_shared/tech-stack.md`
- Reference (every run): `../../../_shared/engineering-standards.md`
- Reference (every run): `../../../_shared/agile-rituals.md`

Do NOT load: other features or `01_clarify-and-spec/output/clarifications.md` unless `spec.md` explicitly points to it.

## Process
1. If `../01_clarify-and-spec/output/spec.md` is missing or not approved, stop and say so.
2. Inspect only the relevant existing files in `src/` or `tests/` needed to integrate cleanly.
3. Write `output/design.md` covering:
   - Files to create or modify (`src/`, `tests/`, config)
   - Module interfaces, data flow, and threading/lifecycle behavior (hotkey, mic capture, tray icon, local API call)
   - Error handling and edge cases
   - Automated test plan (what `pytest` cases will verify each acceptance criterion and how hardware/network boundaries are mocked)
4. Update `../CONTEXT.md` frontmatter `status:` to `design` and run `py -I _tools/index.py features`.

## Outputs
- `design.md` -> `output/`

## Check
The user explicitly reviews and approves `output/design.md` (editing in place if needed). **Hard stop:** do not write or modify any code in `src/` or `tests/` until the user approves `design.md`.
