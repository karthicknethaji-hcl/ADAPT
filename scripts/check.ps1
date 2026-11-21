# The one gate for everything. Runs every step, prints a summary table, and exits 1 if any step failed.
# It uses the project venv only, never the global Python. It never calls the live API: the smoke test
# is scripts/smoke-api.ps1. Frontend steps: ESLint, tsc, Prettier, the style check (which also checks
# that tokens.css matches tokens.json), the licence report, and Vitest.
# Works on Windows PowerShell 5.1 and PowerShell 7.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$frontend = Join-Path $root 'frontend'

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host "Project venv not found at $python"
    Write-Host 'Create it first: python -m venv .venv, then pip install -r backend/requirements-dev.txt'
    exit 2
}

# The golden tests read the real BASF reference file, which only some machines have. Without it they
# skip, and a green pytest then proves less than it seems to. This step runs them alone and PRINTS how
# many ran and how many skipped, so nobody reads a skip as a pass (M2 change request, decision D11).
# A milestone sign-off needs one run where they ran: set GOLDEN_REQUIRED=1 and a skip fails instead.
function Invoke-GoldenTests {
    $lines = & $python -m pytest -m golden -q -rs 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $lines | ForEach-Object { Write-Host $_ }
    $text = $lines -join "`n"
    $ran = 0
    $skipped = 0
    if ($text -match '(\d+) passed') { $ran = [int]$Matches[1] }
    if ($text -match '(\d+) skipped') { $skipped = [int]$Matches[1] }
    $global:GoldenSummary = "Golden tests: $ran ran, $skipped skipped"
    if ($ran -eq 0 -and $skipped -gt 0) {
        $global:GoldenSummary += ' (the real reference file is absent here: these did NOT run; a sign-off needs a run where they did)'
    }
    $global:LASTEXITCODE = $code
}

$steps = @(
    @{ Name = 'ruff check';        Dir = $root;     Run = { & $python -m ruff check . } },
    @{ Name = 'ruff format check'; Dir = $root;     Run = { & $python -m ruff format --check . } },
    @{ Name = 'mypy (strict)';     Dir = $root;     Run = { & $python -m mypy } },
    @{ Name = 'pytest';            Dir = $root;     Run = { & $python -m pytest -q } },
    @{ Name = 'golden tests';      Dir = $root;     Run = { Invoke-GoldenTests } },
    @{ Name = 'eslint';            Dir = $frontend; Run = { & npm run lint --silent } },
    @{ Name = 'tsc (typecheck)';   Dir = $frontend; Run = { & npm run typecheck --silent } },
    @{ Name = 'prettier';          Dir = $frontend; Run = { & npm run format:check --silent } },
    @{ Name = 'style check';       Dir = $frontend; Run = { & npm run style --silent } },
    @{ Name = 'licences';          Dir = $frontend; Run = { & npm run licences --silent } },
    @{ Name = 'vitest';            Dir = $frontend; Run = { & npm test --silent } },
    @{ Name = 'build + check';     Dir = $frontend; Run = { & npm run build --silent } }
)

$results = @()
foreach ($step in $steps) {
    Write-Host ''
    Write-Host "=== $($step.Name) ===" -ForegroundColor Cyan
    $global:LASTEXITCODE = 0
    $started = Get-Date
    Push-Location -LiteralPath $step.Dir
    try {
        & $step.Run
        $code = $LASTEXITCODE
    }
    catch {
        Write-Host $_.Exception.Message
        $code = 1
    }
    finally {
        Pop-Location
    }
    $seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
    $results += [pscustomobject]@{
        Step    = $step.Name
        Result  = $(if ($code -eq 0) { 'PASS' } else { 'FAIL' })
        Seconds = $seconds
    }
}

Write-Host ''
Write-Host '=== Summary ===' -ForegroundColor Cyan
$results | Format-Table -AutoSize | Out-Host
if ($global:GoldenSummary) { Write-Host $global:GoldenSummary -ForegroundColor Yellow }

if ($results | Where-Object { $_.Result -eq 'FAIL' }) {
    Write-Host 'CHECK FAILED' -ForegroundColor Red
    exit 1
}
Write-Host 'ALL CHECKS PASSED' -ForegroundColor Green
exit 0
