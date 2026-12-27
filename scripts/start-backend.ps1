# Starts the SERP AI FastAPI backend on http://127.0.0.1:8000 (API docs at /docs)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Run scripts\setup.ps1 first." -ForegroundColor Red; exit 1 }
Write-Host "Applying database migrations..." -ForegroundColor Cyan
& $py -m alembic upgrade head
Write-Host "Starting SERP AI backend on http://127.0.0.1:8000" -ForegroundColor Magenta
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
