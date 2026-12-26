<#
.SYNOPSIS
    Run every check: backend tests, frontend type-check + build, frontend lint.

.EXAMPLE
    .\scripts\check.ps1
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$failed = @()

function Invoke-Step([string]$name, [scriptblock]$action) {
    Write-Host "`n== $name" -ForegroundColor Cyan
    & $action
    if ($LASTEXITCODE -ne 0) { $script:failed += $name }
}

Invoke-Step 'pytest' { & $python -m pytest -q (Join-Path $root 'backend\tests') }

Push-Location (Join-Path $root 'frontend')
try {
    if (-not (Test-Path 'node_modules')) { npm install --no-fund --no-audit }
    Invoke-Step 'npm run build' { npm run build }
    Invoke-Step 'npm run lint' { npm run lint }
}
finally {
    Pop-Location
}

if ($failed.Count) {
    Write-Host "`nFAILED: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "`nAll checks passed." -ForegroundColor Green
