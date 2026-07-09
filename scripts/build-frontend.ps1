Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"

Set-Location $frontend
npm install
npm run build
Write-Host "Frontend build completed: frontend\dist" -ForegroundColor Green
