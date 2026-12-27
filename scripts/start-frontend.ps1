# Starts the SERP AI React frontend on http://localhost:5173
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\frontend"
if (-not (Test-Path "node_modules")) { npm install }
Write-Host "Starting SERP AI frontend on http://localhost:5173" -ForegroundColor Magenta
npm run dev
