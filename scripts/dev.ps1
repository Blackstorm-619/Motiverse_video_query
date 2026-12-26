<#
.SYNOPSIS
    Start the FastAPI backend and the Vite frontend together for local development.

.DESCRIPTION
    Backend:  http://127.0.0.1:8000  (API docs at /docs)
    Frontend: http://localhost:5173  (proxies /api to the backend)

    Press Ctrl+C to stop both. Settings come from .env (see .env.example);
    with no .env the app runs offline on the synthetic sample with the stub parser.

.EXAMPLE
    .\scripts\dev.ps1
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root '.venv\Scripts\video-query-api.exe'

if (-not (Test-Path $api)) {
    Write-Host 'Backend not installed. Run these first:' -ForegroundColor Yellow
    Write-Host '  python -m venv .venv'
    Write-Host '  .\.venv\Scripts\Activate.ps1'
    Write-Host '  pip install -e ".[dev]"'
    exit 1
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Host 'npm not found. Install Node.js 20+ from https://nodejs.org' -ForegroundColor Yellow
    exit 1
}

$frontend = Join-Path $root 'frontend'
if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
    Write-Host 'Installing frontend dependencies...'
    Push-Location $frontend
    try { npm install --no-fund --no-audit } finally { Pop-Location }
}

Write-Host 'Starting backend on http://127.0.0.1:8000 ...' -ForegroundColor Cyan
$backend = Start-Process -FilePath $api -WorkingDirectory $root -NoNewWindow -PassThru

try {
    Write-Host 'Starting frontend on http://localhost:5173 ...' -ForegroundColor Cyan
    Push-Location $frontend
    npm run dev
}
finally {
    Pop-Location
    if ($backend -and -not $backend.HasExited) {
        Write-Host 'Stopping backend...'
        Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    }
}
