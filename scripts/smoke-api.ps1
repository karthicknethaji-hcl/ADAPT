# API smoke test: one model lookup and four short calls to the live Anthropic API (chat,
# structured output, vision, a planted instruction). Every input is synthetic. It is NOT part of
# check.ps1 or pytest.
# Needs .env with ANTHROPIC_API_KEY, the ANTHROPIC_MODEL_* names and LIVE_AI_ENABLED=true.
# Exit code: 0 pass, 1 fail, 2 the project venv is missing.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host "Project venv not found at $python"
    Write-Host 'Create it first: python -m venv .venv, then pip install -r backend/requirements-dev.txt'
    exit 2
}

Push-Location -LiteralPath (Join-Path $root 'backend')
try {
    & $python -m ai.smoke
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $code
