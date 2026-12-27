# Opens the backend and frontend in two PowerShell windows.
$root = Split-Path -Parent $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$root\scripts\start-backend.ps1`""
Start-Sleep -Seconds 3
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$root\scripts\start-frontend.ps1`""
Write-Host "SERP AI is starting. Open http://localhost:5173 in your browser." -ForegroundColor Green
