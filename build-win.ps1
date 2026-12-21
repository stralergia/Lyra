$ErrorActionPreference = "Stop"

$iconPath = Join-Path $PSScriptRoot "assets\lyra.ico"
$iconArgs = @()
if (Test-Path $iconPath) {
    $iconArgs = @("--icon", $iconPath)
}

.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --windowed `
  --name "Lyra" `
  --paths "." `
  --add-data "ui;ui" `
  --add-data "assets;assets" `
  --collect-all "ytmusicapi" `
  --collect-all "pytubefix" `
  @iconArgs `
  main.py

$distDir = Join-Path $PSScriptRoot "dist\Lyra"
$resDir = Join-Path $distDir "resources"
New-Item -ItemType Directory -Path $resDir -Force | Out-Null

$mpvExe = "C:\Program Files\MPV Player\mpv.exe"
if (Test-Path $mpvExe) { Copy-Item $mpvExe (Join-Path $resDir "mpv.exe") -Force }

$venvYtdlp = Join-Path $PSScriptRoot ".venv\Scripts\yt-dlp.exe"
if (Test-Path $venvYtdlp) { Copy-Item $venvYtdlp (Join-Path $resDir "yt-dlp.exe") -Force }

Write-Host "HAZIR: $distDir\Lyra.exe"
