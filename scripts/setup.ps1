# SERP AI - one-time setup for Windows (PowerShell)
# Run from the project root:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Write-Host "SERP AI setup" -ForegroundColor Magenta

function Need($cmd, $hint) {
  if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { Write-Host "Missing: $cmd. $hint" -ForegroundColor Red; exit 1 }
}
Need "python" "Install Python 3.11+ from https://www.python.org/downloads/ (tick 'Add to PATH')."
Need "node" "Install Node.js 20+ from https://nodejs.org/."
Need "npm" "Install Node.js 20+ from https://nodejs.org/."

# ---- Backend ----
Push-Location "$root\backend"
if (-not (Test-Path ".venv")) { python -m venv .venv }
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; Write-Host "Created backend\.env (edit DATABASE_URL / API keys as needed)" -ForegroundColor Yellow }
Pop-Location

# ---- Frontend ----
Push-Location "$root\frontend"
npm install
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Pop-Location

# ---- PostgreSQL (optional, via Docker) ----
if (Get-Command docker -ErrorAction SilentlyContinue) {
  Write-Host "Docker found - starting PostgreSQL container (docker-compose.db.yml)..." -ForegroundColor Cyan
  Push-Location $root
  docker compose -f docker-compose.db.yml up -d
  Pop-Location
} else {
  Write-Host "Docker not found. Make sure a PostgreSQL server is running and DATABASE_URL in backend\.env points to it." -ForegroundColor Yellow
}
Write-Host "Setup complete. Start everything with:  powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1" -ForegroundColor Green
