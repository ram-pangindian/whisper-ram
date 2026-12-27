---
title: "Feature 3.2: External config.json Configuration"
description: "Move hardcoded Whisper settings (hotkey, microphone device ID, notes output directory, server host/port, hold duration, glossary path, and audio feedback settings) into a project-root config.json loaded at startup with safe fallback defaults."
status: done
---

# 09-external-config-json - Feature 3.2: External config.json Configuration

Status lifecycle: `intake` -> `spec` -> `design` -> `implement` -> `verify` -> `done`.
Update `status:` in frontmatter as stages complete, then run `py -I _tools/index.py features`.

## Stages

| Stage | Status check |
|---|---|
| [01_clarify-and-spec](01_clarify-and-spec/CONTEXT.md) | `01_clarify-and-spec/output/spec.md` approved by user |
| [02_design](02_design/CONTEXT.md) | `02_design/output/design.md` approved by user |
| [03_implement](03_implement/CONTEXT.md) | `03_implement/output/implementation.md` written |
| [04_verify](04_verify/CONTEXT.md) | `04_verify/output/check.md` first line is `pass` |
| [05_release-and-retro](05_release-and-retro/CONTEXT.md) | `CHANGELOG.md` updated + `05_release-and-retro/output/retro.md` written |
