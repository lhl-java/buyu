param(
    [switch]$PreviewOnly,
    [string]$CherryPickCommit,
    [switch]$BypassLocalProxy
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$serverDir = Join-Path $root "buyu-server"

$gitArgs = @()
if ($BypassLocalProxy) {
    $gitArgs += @(
        "-c", "http.https://github.com.proxy=",
        "-c", "http.https://objects.githubusercontent.com.proxy=",
        "-c", "http.https://api.github.com.proxy=",
        "-c", "http.proxy=",
        "-c", "https.proxy="
    )
}

$hasUpstream = git -C $serverDir remote | Where-Object { $_ -eq "upstream" }
if (-not $hasUpstream) {
    git -C $serverDir remote add upstream https://github.com/luyuan-cpp/xuanming-server-mmo.git
}

Write-Host "==> Fetching upstream (luyuan-cpp/xuanming-server-mmo)..." -ForegroundColor Cyan
& git -C $serverDir @gitArgs fetch upstream main

$ahead = git -C $serverDir log --oneline HEAD..upstream/main
if (-not $ahead) {
    Write-Host "==> buyu-server already contains all commits from upstream/main." -ForegroundColor Green
    exit 0
}

Write-Host "==> Commits available in upstream/main:" -ForegroundColor Yellow
$ahead | ForEach-Object { Write-Host "  $_" }

if ($PreviewOnly) {
    Write-Host "`nRun without -PreviewOnly to merge, or pass -CherryPickCommit <sha> to pick a specific fix." -ForegroundColor Cyan
    exit 0
}

if ($CherryPickCommit) {
    Write-Host "==> Cherry-picking $CherryPickCommit into buyu-server..." -ForegroundColor Cyan
    git -C $serverDir cherry-pick -x $CherryPickCommit
} else {
    Write-Host "==> Merging upstream/main into buyu-server..." -ForegroundColor Cyan
    git -C $serverDir merge --no-ff upstream/main -m "Merge upstream xuanming-server-mmo bugfixes into buyu-server"
}

Write-Host "==> Sync completed. Run server tests, then commit updated buyu-server pointer in parent buyu repo." -ForegroundColor Green
