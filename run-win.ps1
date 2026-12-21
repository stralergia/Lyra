$env:PYTHONUTF8 = "1"
$env:QTWEBENGINE_CHROMIUM_FLAGS = "--disable-gpu-sandbox --disable-features=WebGPU"
$env:XDG_DATA_HOME = "$env:LOCALAPPDATA\lyra-data"
$env:QT_QUICK_CONTROLS_STYLE = "Fusion"
$mpvDir = "C:\Program Files\MPV Player"
if (Test-Path $mpvDir) { $env:PATH = "$mpvDir;$env:PATH" }

try {
    .\.venv\Scripts\python.exe .\main.py @args
} finally {
    Get-Process -Name mpv -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
