$ErrorActionPreference = "Stop"

if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
if (Test-Path .\requirements-win.txt) {
    .\.venv\Scripts\pip.exe install -r .\requirements-win.txt
} else {
    .\.venv\Scripts\pip.exe install PySide6 ytmusicapi pytubefix requests
}

.\.venv\Scripts\python.exe .\main.py
