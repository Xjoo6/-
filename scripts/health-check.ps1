param(
  [string]$BaseUrl = "http://127.0.0.1:5000",
  [string]$Username = "admin",
  [string]$Password = "admin123"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Host "Checking backend health..."
$health = Invoke-RestMethod -Method Get -Uri "$BaseUrl/api/health"
if ($health.code -ne 0) {
  throw "Health check failed"
}

Write-Host "Checking login API..."
$loginBody = @{ username = $Username; password = $Password } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/login" -ContentType "application/json" -Body $loginBody
if ($login.code -ne 0 -or -not $login.data.token) {
  throw "Login API check failed"
}

$headers = @{ Authorization = "Bearer $($login.data.token)" }

Write-Host "Checking user info API..."
$user = Invoke-RestMethod -Method Get -Uri "$BaseUrl/api/user/info" -Headers $headers
if ($user.code -ne 0) {
  throw "User info API check failed"
}

Write-Host "Checking dashboard API..."
$dashboard = Invoke-RestMethod -Method Get -Uri "$BaseUrl/api/dashboard/summary" -Headers $headers
if ($dashboard.code -ne 0) {
  throw "Dashboard API check failed"
}

Write-Host "Health check passed." -ForegroundColor Green
