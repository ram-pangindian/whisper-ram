# Whisper - Feature SDLC

The flow in one line: clarify with recommendations -> spec -> design approval -> implement in venv -> automated tests -> release notes & retro.

## Feature lifecycle

Every feature is a copy of `_templates/feature-template/` placed at `features/NN-feature-slug/` (e.g., `features/01-push-to-talk-core/`). Its `CONTEXT.md` carries a `status:` frontmatter field: `intake` -> `spec` -> `design` -> `implement` -> `verify` -> `done`.

| Stage | Job | Gate / Check |
|---|---|---|
| `01_clarify-and-spec` | ask clarifying questions, write spec | Person answers questions (with recommendations) and approves `spec.md` |
| `02_design` | design architecture and test plan | Person approves `design.md` before any coding |
| `03_implement` | build code and tests in `.venv` | Summary written; handed to automated verification |
| `04_verify` | run automated test suite | `.venv` pytest run writes `output/check.md` (`pass` or `fail: <why>`) |
| `05_release-and-retro` | ship release notes and retro | Person confirms `CHANGELOG.md`, `retro.md`, and `features/_index.md` |

Each stage's own `CONTEXT.md` holds its exact inputs, process, outputs, and check.

## Factory vs. Product

- **Factory (stable, every feature):** `_shared/` ([tech-stack.md](_shared/tech-stack.md), [engineering-standards.md](_shared/engineering-standards.md), [agile-rituals.md](_shared/agile-rituals.md))
- **Product (new each feature):** `features/NN-slug/*/output/`, plus resulting edits in `src/`, `tests/`, and [CHANGELOG.md](CHANGELOG.md)

## Status & Index

Status lives on disk: a stage is complete when its `output/` holds its artifact and any `check.md` says `pass`. After creating or updating a feature's status, rebuild the feature index from the workspace root:

`py -I _tools/index.py features`
