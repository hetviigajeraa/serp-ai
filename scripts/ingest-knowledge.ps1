# Embeds the knowledge base and stores it in the database (Supabase/PostgreSQL). Safe to repeat.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Run scripts\setup.ps1 first." -ForegroundColor Red; exit 1 }
& $py -m app.knowledge.cli ingest
