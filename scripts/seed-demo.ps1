Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"

Set-Location $backend
flask --app app seed-demo
Write-Host "Demo data generated." -ForegroundColor Green
