# Asks for your free Google keys and saves them in backend\.env (never printed, never sent anywhere).
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root "backend\.env"
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $root "backend\.env.example") $envFile }

function Read-Secret($prompt) {
  $s = Read-Host $prompt -AsSecureString
  [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
}
function Set-Var($name, $value) {
  if (-not $value) { return }
  $lines = Get-Content $envFile
  if ($lines -match "^$name=") { $lines = $lines -replace "^$name=.*", "$name=$value" } else { $lines += "$name=$value" }
  Set-Content $envFile $lines
}

Write-Host ""
Write-Host "1) Gemini key (makes explanations specific to each page)."
Write-Host "   Get it free: https://aistudio.google.com/apikey"
Set-Var "GEMINI_API_KEY" (Read-Secret "   Paste Gemini key (or press Enter to skip)")
Write-Host ""
Write-Host "2) PageSpeed key (measures real site speed)."
Write-Host "   Get it free: https://developers.google.com/speed/docs/insights/v5/get-started  (click 'Get a Key')"
Set-Var "PAGESPEED_API_KEY" (Read-Secret "   Paste PageSpeed key (or press Enter to skip)")
Write-Host ""
Write-Host "Saved to backend\.env. Now restart the backend, then run a new check."
