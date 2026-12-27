# Retrospective - Feature 3.2: External config.json Configuration

## 1. What went well
- Keeping `config.json` flat and validating each key independently in `load_config()` guarantees that a single typo (or accidental non-loopback host) never breaks startup or discards valid sibling settings.
- Switching argparse defaults on overridable flags to `None` made `CLI > config.json > built-in defaults` resolution clean and unambiguous.

## 2. What caused friction or rework
- Changing the startup log string from `"Listening for Right Ctrl"` to `"Listening for ctrl_r"` briefly tripped `test_cli_main_handles_ctrl_c_cleanly`; mapping `"ctrl_r"` to the friendly label `"Right Ctrl"` fixed both UX readability and test compatibility in one line.

## 3. Concrete adjustment for the next feature
- Keep user-facing display labels (like `"Right Ctrl"` for `"ctrl_r"`) consistent when introducing configurable identifiers, and reuse `AppConfig` as the single source of truth for any future system tray or startup script features.
