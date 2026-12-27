# Clarifications - Feature 2.1: Dynamic Tech Glossary Biasing

All recommendations were accepted by the user (`accept all`).

1. **Glossary file path & CLI flags**
   - **Decision:** Place `glossary.txt` at the project root (`glossary.txt`), load it automatically on every transcription request in `ptt.py`, and add `--glossary <path>` and `--no-glossary` CLI flags to `ptt.py` (with an optional `prompt` parameter in `client.py`).
2. **File format & parsing (`#` comments and multi-line lists)**
   - **Decision:** Support multi-line plain text where blank lines and `#` comment lines are ignored, and remaining lines are joined cleanly into a single trimmed prompt string before sending in `data["prompt"]`.
3. **Behavior if `glossary.txt` exceeds 150 words**
   - **Decision:** Keep the starter `glossary.txt` around ~90–110 words (strictly under 150 words). If user edits push the parsed prompt past 150 words at runtime, log a non-blocking warning while still sending the prompt.
4. **Missing, empty, or unreadable `glossary.txt` handling**
   - **Decision:** If `glossary.txt` is missing or empty, silently omit the `prompt` form field and transcribe normally. If an OS read error occurs (e.g., transient file lock while saving), log a brief warning and still transcribe without `prompt`.
5. **Starter glossary vocabulary**
   - **Decision:** Ship a balanced ~90–110 word starter `glossary.txt` covering common IT, software engineering, cloud/DevOps, Python, and AI terms/acronyms.
