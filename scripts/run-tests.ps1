# Runs backend tests, frontend type check, frontend tests and the production build.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location "$root\backend"
& ".\.venv\Scripts\python.exe" -m pytest -q
Pop-Location
Push-Location "$root\frontend"
npm run typecheck
npm test
npm run build
Pop-Location
