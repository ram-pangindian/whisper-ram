pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 33 passed in 0.43s (Python 3.12.0, pytest 9.2.0)

Coverage against `spec.md`:
- AC-1 (RAM-only 16 kHz mono 16-bit PCM WAV): `test_encode_pcm_to_wav_bytes_produces_valid_16khz_mono_pcm`, `test_recorder_start_stop_returns_wav_bytes_in_ram` PASSED
- AC-2 (`AudioRecorder` lifecycle & cleanup): `test_recorder_start_stop_returns_wav_bytes_in_ram`, `test_recorder_invalid_state_transitions_raise`, `test_recorder_close_is_idempotent_and_cleans_up_active_stream` PASSED
- AC-3 (RAM safety cap): `test_recorder_enforces_max_duration_safety_cap` PASSED
- AC-4 (`record_seconds` & error wrapping): `test_recorder_wraps_stream_open_and_start_errors_and_cleans_up`, `test_record_seconds_records_for_requested_duration_and_validates_input` PASSED
- AC-5 (Standalone 3-second test & `--transcribe`): `test_cli_main_3s_capture_prints_wav_stats`, `test_cli_main_with_transcribe_flag_posts_ram_buffer`, `test_cli_main_handles_capture_error_cleanly` PASSED
- AC-6 (Headless automated `pytest` suite): All 33 tests pass offline without a physical microphone, PortAudio DLL load, or live `whisper-server`.
