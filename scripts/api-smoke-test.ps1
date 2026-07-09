param(
  [string]$BaseUrl = "http://127.0.0.1:5000",
  [string]$Username = "admin",
  [string]$Password = "admin123"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-Ok($Response, $Name) {
  if ($null -eq $Response) {
    throw "$Name returned empty response"
  }
  if ($Response.code -ne 0) {
    throw "$Name failed: $($Response.message)"
  }
  Write-Host "[OK] $Name"
}

function Invoke-Api($Method, $Path, $Token, $Body = $null) {
  $headers = @{}
  if ($Token) {
    $headers.Authorization = "Bearer $Token"
  }
  $uri = "$BaseUrl$Path"
  if ($null -ne $Body) {
    $json = $Body | ConvertTo-Json -Depth 20
    return Invoke-RestMethod -Method $Method -Uri $uri -Headers $headers -ContentType "application/json" -Body $json
  }
  return Invoke-RestMethod -Method $Method -Uri $uri -Headers $headers
}

Write-Host "Running API smoke test against $BaseUrl"

$health = Invoke-Api Get "/api/health" $null
Assert-Ok $health "health"

$login = Invoke-Api Post "/api/login" $null @{ username = $Username; password = $Password }
Assert-Ok $login "login"
$token = $login.data.token

$userInfo = Invoke-Api Get "/api/user/info" $token
Assert-Ok $userInfo "user info"

$categories = Invoke-Api Get "/api/person-categories?page_size=100" $token
Assert-Ok $categories "person categories"
if ($categories.data.items.Count -eq 0) {
  throw "No person categories found. Run scripts\seed-demo.ps1 first."
}

$groups = Invoke-Api Get "/api/groups?page_size=100" $token
Assert-Ok $groups "groups"

$persons = Invoke-Api Get "/api/persons?page_size=100" $token
Assert-Ok $persons "persons"
if ($persons.data.items.Count -eq 0) {
  throw "No persons found. Run scripts\seed-demo.ps1 first."
}

$templates = Invoke-Api Get "/api/templates?template_type=duty&page_size=100" $token
Assert-Ok $templates "duty templates"
if ($templates.data.items.Count -eq 0) {
  throw "No duty templates found. Run scripts\seed-demo.ps1 first."
}

$template = $templates.data.items[0]
$category = $categories.data.items[0]

$payload = @{
  task_name = "API Smoke Test Duty"
  template_id = $template.id
  selection_type = "category"
  category_id = $category.id
}

$generated = Invoke-Api Post "/api/schedules/rule-generate" $token $payload
Assert-Ok $generated "rule schedule generate"
$taskId = $generated.data.task.id

$results = Invoke-Api Get "/api/schedules/$taskId/results" $token
Assert-Ok $results "schedule results"
if ($results.data.Count -eq 0) {
  throw "Generated schedule has no results"
}

$dutyTable = Invoke-Api Get "/api/schedules/$taskId/duty-table" $token
Assert-Ok $dutyTable "duty table"
if ($dutyTable.data.time_slots.Count -eq 0) {
  throw "Duty table has no time slots"
}

$conflict = Invoke-Api Post "/api/schedules/check-conflict" $token @{ task_id = $taskId }
Assert-Ok $conflict "conflict check"

$dashboard = Invoke-Api Get "/api/dashboard/summary" $token
Assert-Ok $dashboard "dashboard summary"

$personLogin = Invoke-Api Post "/api/login" $null @{ username = "20230001"; password = "123456" }
if ($personLogin.code -eq 0) {
  $personToken = $personLogin.data.token
  $mySchedules = Invoke-Api Get "/api/my/schedules" $personToken
  Assert-Ok $mySchedules "person my schedules"

  $blocked = $false
  try {
    Invoke-Api Get "/api/persons?page_size=1" $personToken | Out-Null
  } catch {
    $blocked = $true
    Write-Host "[OK] person backend access blocked"
  }
  if (-not $blocked) {
    throw "Person account should not access admin persons API"
  }
} else {
  Write-Host "[SKIP] demo person login failed. Run scripts\seed-demo.ps1 to create 20230001."
}

Write-Host "API smoke test passed." -ForegroundColor Green
