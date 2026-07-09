Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

docker compose up -d --build

Write-Host "Docker deployment started." -ForegroundColor Green
Write-Host "Open: http://127.0.0.1:8080" -ForegroundColor Cyan
Write-Host "Default admin: admin / admin123" -ForegroundColor Cyan
