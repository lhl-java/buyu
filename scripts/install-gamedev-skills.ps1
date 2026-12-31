param([switch]$CheckOnly, [switch]$AllHosts)
$ErrorActionPreference = "Stop"
$arguments = @('-B', (Join-Path $PSScriptRoot 'restore_gamedev_skills.py'))
if ($CheckOnly) { $arguments += '--check' }
if ($AllHosts) { $arguments += '--all-hosts' }
& python @arguments
if ($LASTEXITCODE) { throw "GameDev skill verification failed." }
