pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 52 passed in 0.48s (Python 3.12.0, pytest 9.2.0)

Coverage against `spec.md`:
- AC-1 (WAV buffer posted to loopback `http://127.0.0.1:8765/inference`): `test_ptt_stop_posts_ram_wav_and_prints_trimmed_transcript` PASSED
- AC-2 (Non-blocking background worker dispatch): `test_default_task_runner_dispatches_non_blocking_background_thread` PASSED
- AC-3 (Whitespace normalization & blank audio filtering): `test_clean_transcript_strips_whitespace_and_filters_blank_audio` (5 cases), `test_blank_audio_logs_empty_and_skips_on_transcript` PASSED
- AC-4 (Timeout & connection error resilience): `test_timeout_and_connection_error_logged_cleanly_and_listener_recovers` PASSED
- AC-5 (CLI default transcription, `--url`, `--timeout`, `--no-transcribe`): `test_cli_main_enables_transcription_by_default_and_respects_no_transcribe` PASSED
- AC-6 (Headless automated `pytest` suite): All 52 tests pass offline without a live `whisper-server`, mic, or real OS keyboard hooks.
