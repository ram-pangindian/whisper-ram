# Clarifications — Feature 1.2: In-Memory Audio Recorder

## Q1. Module location
- **Question:** Where should `audio.py` live?
- **Recommendation:** Place it at `src/whisper_app/audio.py` and export its public API from `src/whisper_app/__init__.py`.
- **Decision:** Accepted recommendation.

## Q2. Recording API shape (`start()`/`stop()` + fixed-duration helper)
- **Question:** Should `audio.py` provide non-blocking `start()`/`stop()` for push-to-talk alongside a fixed-duration helper?
- **Recommendation:** Provide `AudioRecorder` (`start()` using `sounddevice.InputStream` callback appending `int16` chunks in RAM; `stop() -> io.BytesIO` returning a rewound 16 kHz mono 16-bit PCM WAV buffer) plus `record_seconds(duration: float = 3.0) -> io.BytesIO`.
- **Decision:** Accepted recommendation.

## Q3. Microphone selection & error handling
- **Question:** How should device selection and failure cases (missing mic, stream open error, double `start()`, `stop()` before `start()`) behave?
- **Recommendation:** Default to OS default mic (`device=None`, overridable), wrap `sounddevice` / PortAudio errors in `AudioCaptureError`, guarantee stream cleanup on exit/error, and raise `AudioCaptureError` on invalid state transitions (`start()` while already recording, `stop()` when not recording).
- **Decision:** Accepted recommendation.

## Q4. Standalone 3-second test block (`if __name__ == "__main__":`)
- **Question:** What should running `.\.venv\Scripts\python.exe .\src\whisper_app\audio.py` output?
- **Recommendation:** Record 3 seconds into RAM, verify the in-memory WAV header (16 kHz, mono, 16-bit PCM), print byte size, duration, and peak/RMS signal level, and support an optional `--transcribe` flag to send the RAM buffer to `http://127.0.0.1:8765/inference`.
- **Decision:** Accepted recommendation.

## Q5. RAM safety cap for long recordings
- **Question:** Should `AudioRecorder` guard against runaway RAM usage if a key-release event is missed?
- **Recommendation:** Include an optional `max_duration_seconds: float | None = 300.0` cap (5 minutes ≈ 9.6 MB at 16 kHz mono 16-bit PCM) that stops buffering once reached, while allowing any shorter non-empty capture to return a valid WAV `BytesIO`.
- **Decision:** Accepted recommendation.
