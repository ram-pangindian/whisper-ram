# Whisper

Agile SDLC workspace for Whisper, an offline push-to-talk headless desktop speech-to-text utility. Each feature runs through gated stages and ships passing tests, updated release notes, and a retro.

## Where things live

| Folder | What it holds |
|---|---|
| `features/` | feature records (one folder per feature); see [features/_index.md](features/_index.md) |
| `_shared/` | factory: tech stack, engineering standards, and Agile rituals |
| `_templates/` | blank starter: copy [feature-template](_templates/feature-template/CONTEXT.md) for every new feature |
| `_tools/` | workspace scripts (`links.py` checks links/inputs; `index.py` rebuilds `features/_index.md`) |
| `src/` | Python utility source code and plain-text config |
| `tests/` | automated `pytest` test suite |
| `CHANGELOG.md` | [release notes](CHANGELOG.md), updated at the end of every feature |

## Route by what just happened

| If | Go to | Then stop at |
|---|---|---|
| starting a new feature | copy `_templates/feature-template/` -> `features/NN-slug/`, then read [CONTEXT.md](CONTEXT.md) | `01_clarify-and-spec` questions |
| resuming a feature | [features/_index.md](features/_index.md) -> that feature's `CONTEXT.md` | current stage's check |
| a stage passed its check | next numbered stage's `CONTEXT.md` inside that feature | that stage's check |
| asked for status | scan `features/*/CONTEXT.md`, each stage's `output/`, and any `check.md` | report what exists |

## The one rule

Nothing moves to the next stage until the current stage's check passes. Never skip clarifying questions before a spec, never code before design approval, and never close a feature without passing automated tests.
