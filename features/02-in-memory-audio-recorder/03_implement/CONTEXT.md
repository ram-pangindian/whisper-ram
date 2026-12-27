# 03_implement - build feature code and tests

One job: implement the approved design in `src/` and its automated tests in `tests/` using the project `.venv`.

## Inputs
- Working (this run): `../02_design/output/design.md`
- Reference (every run): `../../../_shared/tech-stack.md`
- Reference (every run): `../../../_shared/engineering-standards.md`

Do NOT load: other features, `01_clarify-and-spec/output/clarifications.md`, or unrelated modules.

## Process
1. If `../02_design/output/design.md` is missing or unapproved, stop and say so.
2. Ensure the project virtual environment `.venv` exists and contains the required packages (never install into system Python).
3. Implement the code changes in `src/` and automated `pytest` tests in `tests/` strictly following `design.md` and `engineering-standards.md`.
4. If an unexpected constraint forces a meaningful design change, stop and return to `02_design` for approval before diverging.
5. Write `output/implementation.md` listing files created/changed, dependencies added (if any), and how to run the feature locally.
6. Update `../CONTEXT.md` frontmatter `status:` to `implement` and run `py -I _tools/index.py features`.

## Outputs
- `implementation.md` -> `output/`
- Code changes in `src/` and automated tests in `tests/`

## Check
All files planned in `design.md` (both `src/` and `tests/`) exist and are summarized in `output/implementation.md`. Proceed immediately to `04_verify` for automated test verification.
