# Specification - Feature 3.1: Lightweight Audio Feedback Cues

## Goal
Provide subtle, distinct, headless audio feedback cues (`src/whisper_app/feedback.py`) so the user knows by ear—without any GUI window or terminal focus—when recording has started, when a transcript has been copied/saved, or when an error occurred (such as `whisper-server` being unreachable or mic capture failing).

## User Stories / Behavior
- **As a user holding Right Ctrl for 1.5s**, I want to hear a brief, subtle high ping the instant recording begins so I know I can release the key and start speaking without checking the terminal.
- **As a user who just finished dictating**, I want a pleasant two-note ascending chime once the transcript is copied to my clipboard and/or appended to my daily Markdown note so I know it is ready to paste.
- **As a user**, I want a low descending two-note error tone whenever `whisper-server` is unreachable/times out, mic capture fails, or output delivery completely fails, so I immediately know my dictation did not go through.
- **As a user in a quiet room**, I want to pass `--no-sound` to `ptt.py` to mute all cues cleanly, and I want to run `feedback.py` standalone to audition the three tones anytime.

## Acceptance Criteria
1. **Pure-RAM tone synthesis (`feedback.py`):**
   - Synthesizes float32 mono sine-wave waveforms in RAM using `numpy` with smooth fade-in/out ramps (no clicks) and default subtle gain (`0.15`).
   - Three distinct cue types are supported:
     - `"start"`: single tone (`880 Hz`, `70 ms`)
     - `"success"`: two ascending tones (`660 Hz` → `990 Hz`, `60 ms` each, `30 ms` gap)
     - `"error"`: two descending tones (`440 Hz` → `330 Hz`, `90 ms` each, `40 ms` gap)
   - Unknown cue names raise `ValueError`.
2. **Headless, non-blocking playback with safe fallback (`feedback.py`):**
   - Playback uses lazily imported `sounddevice.play()` (never opening a GUI window and never loading PortAudio DLLs during headless `pytest` when a mock `play_fn` is injected).
   - If playback fails (e.g., no audio output device available or `sounddevice` error), `feedback.py` logs a brief warning (when `log_fn` is provided) and returns safely without raising or crashing the listener.
   - When disabled (`enabled=False`), no audio is synthesized or played.
3. **Wired into `ptt.py` lifecycle:**
   - **Recording started:** `PushToTalkListener` invokes the `"start"` cue when recording starts cleanly.
   - **Recording error:** `PushToTalkListener` invokes an `on_error` callback (wired to `"error"` cue) when `recorder.start()` or `recorder.stop()` fails.
   - **Transcription error:** `create_transcription_handler()` invokes `on_error` (wired to `"error"` cue) when `transcribe_wav_bytes()` raises `TranscriptionError` or an unexpected exception.
   - **Transcription success:** When a non-empty transcript is delivered (and at least one enabled output succeeds, or custom `on_transcript` succeeds), plays the `"success"` cue; if all enabled outputs fail (both clipboard and note write fail), plays the `"error"` cue.
   - **Silent / empty recordings:** Discarded silent/muted audio and empty/silence-marker transcripts stay silent (no cue played).
4. **CLI controls & standalone preview:**
   - `ptt.py` enables audio cues by default and supports `--no-sound` to mute all cues.
   - Running `src/whisper_app/feedback.py` directly plays `start`, `success`, and `error` sequentially (with `--cue {all,start,success,error}` and `--volume` options) and exits cleanly with code `0`.
5. **Automated tests pass:**
   - All new and existing `pytest` tests pass headlessly inside `.venv` without touching host audio hardware or opening any window.

## Non-Goals
- No GUI windows, system tray icons, or desktop toast notifications (system tray is a separate upcoming feature).
- No bundled `.wav`/`.mp3` sound asset files on disk (tones are synthesized cleanly in RAM).
- No new third-party dependencies (`numpy` and `sounddevice` are already in `.venv`).

## Constraints
- Offline, headless, zero admin privileges required.
- Hardware boundary (`sounddevice.play`) must be lazily imported and injectable so `pytest` runs deterministically and silently in any headless environment.
- Backward-compatible signatures on `PushToTalkListener`, `create_transcription_handler`, and `create_dual_output_handler` so all 84 existing tests continue passing without breakage.
