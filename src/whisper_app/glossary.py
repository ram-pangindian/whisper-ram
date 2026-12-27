"""Dynamic plain-text glossary loader for whisper-server prompt biasing."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

DEFAULT_GLOSSARY_PATH = Path("glossary.txt")
MAX_RECOMMENDED_WORDS = 150


def parse_glossary_text(raw_text: str) -> str:
    """Normalize glossary text by stripping '#' comments, blank lines, and extra whitespace."""
    entries: list[str] = []
    for raw_line in raw_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        normalized = " ".join(stripped.split()).rstrip(",").strip()
        if normalized:
            entries.append(normalized)
    return ", ".join(entries)


def count_glossary_words(prompt_text: str) -> int:
    """Return the whitespace-delimited word count of a parsed glossary prompt."""
    return len(prompt_text.split())


def load_glossary_prompt(
    glossary_path: Path | str | None = DEFAULT_GLOSSARY_PATH,
    *,
    max_words: int = MAX_RECOMMENDED_WORDS,
    log_fn: Callable[[str], None] | None = None,
) -> str | None:
    """Read and parse glossary.txt fresh from disk for a single transcription request."""
    if glossary_path is None:
        return None

    path = Path(glossary_path)
    if not path.exists():
        return None

    try:
        raw_text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        if log_fn is not None:
            log_fn(f"[Glossary] Warning: could not read {path}: {exc}")
        return None

    prompt = parse_glossary_text(raw_text)
    if not prompt:
        return None

    word_count = count_glossary_words(prompt)
    if word_count > max_words and log_fn is not None:
        log_fn(
            f"[Glossary] Warning: {path} has {word_count} words "
            f"(recommended <= {max_words}); whisper.cpp may truncate long prompts."
        )

    return prompt
