Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"

Set-Location $backend

if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created backend\.env. Please update DATABASE_URL and run again." -ForegroundColor Yellow
  exit 1
}

python -m pip install -r requirements.txt

if (-not (Test-Path "migrations")) {
  flask --app app db init
}

$message = "schema update"
if ($args.Count -gt 0) {
  $message = $args -join " "
}

flask --app app db migrate -m $message
flask --app app db upgrade

Write-Host "Database migration completed." -ForegroundColor Green
