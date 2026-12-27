# 04_verify - run automated test suite

One job: run the automated test suite in `.venv` and record a machine-verifiable `pass` or `fail` verdict before the feature can close.

## Inputs
- Working (this run): `../01_clarify-and-spec/output/spec.md`
- Working (this run): `../03_implement/output/implementation.md`
- Reference (every run): `../../../_shared/engineering-standards.md`
- Reference (every run): `../../../_shared/agile-rituals.md`

Do NOT load: other features or unrelated reference files.

## Process
1. If `../03_implement/output/implementation.md` is missing, stop and say so.
2. Run the automated test suite from the workspace root using the project `.venv`:
   `.\.venv\Scripts\python.exe -m pytest -v`
3. Verify every acceptance criterion in `spec.md` is covered by passing tests.
4. Write `output/check.md` whose **first line** is strictly `pass` or `fail: <short reason>`, followed by the exact command, test counts, and any failure output.
5. If the verdict is `pass`, update `../CONTEXT.md` frontmatter `status:` to `verify` and run `py -I _tools/index.py features`.

## Outputs
- `check.md` -> `output/`

## Check
Automated test run writes `output/check.md` with first line `pass` or `fail: <why>`. A `fail:` verdict stops the feature here and returns to `03_implement` until all automated tests pass.
