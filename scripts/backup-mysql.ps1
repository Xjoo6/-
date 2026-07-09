param(
  [string]$Database = "campus_schedule_system",
  [string]$User = "root",
  [string]$HostName = "127.0.0.1",
  [string]$BackupDir = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
if (-not $BackupDir) {
  $BackupDir = Join-Path $root "backups"
}
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$file = Join-Path $BackupDir "$Database`_$timestamp.sql"

Write-Host "Enter MySQL password to backup $Database ..."
mysqldump -h $HostName -u $User -p --default-character-set=utf8mb4 $Database | Out-File -FilePath $file -Encoding utf8

Write-Host "Backup completed: $file" -ForegroundColor Green
