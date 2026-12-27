"""Whisper offline push-to-talk speech-to-text utility."""

from .audio import (
    DEFAULT_CHANNELS,
    DEFAULT_MAX_DURATION_SECONDS,
    DEFAULT_SAMPLE_RATE,
    AudioCaptureError,
    AudioRecorder,
    encode_pcm_to_wav_bytes,
    inspect_wav_bytes,
    record_seconds,
)
from .client import (
    DEFAULT_SERVER_HOST,
    DEFAULT_SERVER_PORT,
    DEFAULT_SERVER_URL,
    SAMPLE_RATE_HZ,
    TranscriptionError,
    generate_sample_wav_bytes,
    load_wav_bytes,
    transcribe_wav_bytes,
    transcribe_wav_file,
    validate_loopback_url,
)
from .ptt import (
    DEFAULT_HOLD_TO_START_SECONDS,
    DEFAULT_HOTKEY_NAME,
    DEFAULT_TRANSCRIBE_TIMEOUT,
    PushToTalkListener,
    clean_transcript,
    create_transcription_handler,
)

__all__ = [
    "AudioCaptureError",
    "AudioRecorder",
    "DEFAULT_CHANNELS",
    "DEFAULT_HOLD_TO_START_SECONDS",
    "DEFAULT_HOTKEY_NAME",
    "DEFAULT_MAX_DURATION_SECONDS",
    "DEFAULT_SAMPLE_RATE",
    "DEFAULT_SERVER_HOST",
    "DEFAULT_SERVER_PORT",
    "DEFAULT_SERVER_URL",
    "DEFAULT_TRANSCRIBE_TIMEOUT",
    "PushToTalkListener",
    "SAMPLE_RATE_HZ",
    "TranscriptionError",
    "clean_transcript",
    "create_transcription_handler",
    "encode_pcm_to_wav_bytes",
    "generate_sample_wav_bytes",
    "inspect_wav_bytes",
    "load_wav_bytes",
    "record_seconds",
    "transcribe_wav_bytes",
    "transcribe_wav_file",
    "validate_loopback_url",
]
