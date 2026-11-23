# API contract check for the performance work: about eight short live calls with synthetic text
# (headers, schema compile time, the effort setting, speed). NOT part of check.ps1 or pytest.
# Needs .env with ANTHROPIC_API_KEY, the ANTHROPIC_MODEL_* names and LIVE_AI_ENABLED=true.
# Exit code: 0 pass, 1 fail, 2 the project venv is missing.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host "Project venv not found at $python"
    exit 2
}

Push-Location -LiteralPath (Join-Path $root 'backend')
try {
    & $python -m ai.contract_check
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $code
