# Preflight before a demo (M9). No screen. It checks the settings and the AI switches (states only,
# never the key), that the backend listens on this computer only, that the data folder can be
# written, that the SWIFT PTW reference initiative is loaded completely, and makes one
# authenticated call to the Anthropic API from Python when LIVE_AI_ENABLED is on.
# Usage: scripts\preflight.ps1            (with the one API call, if live AI is on)
#        scripts\preflight.ps1 -NoCall    (everything except the API call)
# Exit code: 0 nothing failed, 1 a check failed, 2 the venv is missing or the settings do not load.
param([switch]$NoCall)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host "Project venv not found at $python"
    Write-Host 'Create it first: python -m venv .venv, then pip install -r backend/requirements-dev.txt'
    exit 2
}

$argsList = @('-m', 'app.preflight')
if ($NoCall) { $argsList += '--no-call' }
Push-Location -LiteralPath (Join-Path $root 'backend')
try {
    & $python @argsList
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $code
