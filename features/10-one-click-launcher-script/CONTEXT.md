---
title: "Feature 3.3: One-Click Windows Launcher Script"
description: "Create a one-click Windows launcher that starts whisper-server on 127.0.0.1:8765 (reading config.json), polls until ready, runs ptt.py from .venv, and cleanly terminates both processes on Ctrl+C."
status: done
---

# 10-one-click-launcher-script - Feature 3.3: One-Click Windows Launcher Script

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
