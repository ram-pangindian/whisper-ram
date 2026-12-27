pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 42 passed in 0.47s (Python 3.12.0, pytest 9.2.0)

Coverage against `spec.md`:
- AC-1 (Hold 1.5s to start, early release cancels): `test_release_before_hold_threshold_cancels_without_starting`, `test_hold_threshold_starts_recording_and_release_keeps_recording`, `test_stale_timer_callback_after_release_is_ignored` PASSED
- AC-2 (Release keeps recording; 2nd tap stops & logs buffer size): `test_hold_threshold_starts_recording_and_release_keeps_recording`, `test_second_tap_stops_recording_logs_buffer_size_and_invokes_callback` PASSED
- AC-3 (OS key-repeat spam guard & key filtering): `test_key_repeat_spam_ignored_during_arming_and_recording`, `test_ignores_left_ctrl_and_other_keys` PASSED
- AC-4 (Failure handling & graceful shutdown): `test_recorder_errors_are_logged_without_crashing_listener`, `test_stop_cleans_up_timer_listener_and_recorder` PASSED
- AC-5 (Standalone CLI & clean `Ctrl+C` exit): `test_cli_main_handles_ctrl_c_cleanly` PASSED
- AC-6 (Headless automated `pytest` suite): All 42 tests pass offline without OS keyboard hooks, physical mic, or live `whisper-server`.
