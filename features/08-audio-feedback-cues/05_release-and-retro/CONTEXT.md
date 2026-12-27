# 05_release-and-retro - ship release notes and retro

One job: update release notes, write the feature retrospective, and close the feature record.

## Inputs
- Working (this run): `../01_clarify-and-spec/output/spec.md`
- Working (this run): `../03_implement/output/implementation.md`
- Working (this run): `../04_verify/output/check.md`
- Reference (every run): `../../../_shared/agile-rituals.md`
- Reference (every run): `../../../CHANGELOG.md`

Do NOT load: `src/`, `tests/`, or other features' artifacts.

## Process
1. Check `../04_verify/output/check.md`. If it is missing or its first line is not `pass`, stop — a feature cannot close without passing automated tests.
2. Update `../../../CHANGELOG.md` under `## Unreleased` (or the target release version) with concise, user-facing release notes for this feature.
3. Write `output/retro.md` covering: What went well, What caused friction or rework, and Concrete adjustment for the next feature (noting any suggested edits to `_shared/` or `_templates/`).
4. Update `../CONTEXT.md` frontmatter `status:` to `done`.
5. Run from the workspace root:
   - `py -I _tools/index.py features`
   - `py -I _tools/links.py`

## Outputs
- `retro.md` -> `output/`
- Updated `../../../CHANGELOG.md`
- Updated `../../_index.md`

## Check
The user confirms the release notes in `CHANGELOG.md`, reviews `output/retro.md`, and approves any proposed updates to `_shared/` or `_templates/`.
