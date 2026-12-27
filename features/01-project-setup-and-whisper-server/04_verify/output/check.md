pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 23 passed in 0.72s (Python 3.12.0, pytest 9.2.0)

Coverage against `spec.md`:
- AC-1 (Folder structure & `.gitignore`): `test_project_directories_and_gitignore` PASSED
- AC-2 (`.venv` & requirements files): `test_requirements_files_list_expected_packages`, `test_runtime_dependencies_importable_in_venv` PASSED
- AC-3 (`whisper-server` setup guide): `test_setup_guide_documents_strict_loopback_and_commands` PASSED
- AC-4 (Reusable Python client & CLI script): `test_generate_sample_wav_bytes_*`, `test_transcribe_wav_*`, `test_cli_main_*` PASSED
- AC-5 (Loopback-only guard & `_shared/` port alignment): `test_validate_loopback_url_*`, `test_shared_docs_aligned_to_port_8765` PASSED
- AC-6 (Headless automated `pytest` suite): All 23 tests run offline with mocked HTTP and no live mic or server.
