@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [Whisper] Error: Virtual environment not found at ".venv\Scripts\python.exe".
    echo [Whisper] Create it first: py -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
    exit /b 1
)

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)

".venv\Scripts\python.exe" "src\whisper_app\launcher.py" %*
set "EXIT_CODE=%ERRORLEVEL%"
exit /b %EXIT_CODE%
