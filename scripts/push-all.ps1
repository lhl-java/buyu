param(
    [switch]$IncludeBuyuImageLfsForcePush,
    [switch]$BypassLocalProxy = $true
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

$gitArgs = @()
if ($BypassLocalProxy) {
    $gitArgs += @(
        "-c", "http.https://github.com.proxy=",
        "-c", "http.https://objects.githubusercontent.com.proxy=",
        "-c", "http.https://api.github.com.proxy=",
        "-c", "http.https://raw.githubusercontent.com.proxy=",
        "-c", "http.https://githubusercontent.com.proxy=",
        "-c", "http.https://codeload.github.proxy=",
        "-c", "http.proxy=",
        "-c", "https.proxy="
    )
}

Write-Host "Make sure you have authenticated GitHub as 'lhl-java' and created:" -ForegroundColor Yellow
Write-Host "  1. https://github.com/lhl-java/buyu          (empty Public repo)"
Write-Host "  2. https://github.com/lhl-java/buyu-client   (empty Public repo)"
Write-Host "  3. https://github.com/lhl-java/buyu-server   (Public Fork of luyuan-cpp/xuanming-server-mmo)"
Write-Host ""

if ($IncludeBuyuImageLfsForcePush) {
    $imgSrc = "E:\work\buyu-image"
    Write-Host "==> [1/4] Pushing LFS-migrated lhl-java/buyu-image (--force-with-lease)..." -ForegroundColor Cyan
    & git -C $imgSrc @gitArgs push --force-with-lease origin main
    git -C $imgSrc reflog expire --expire=now --all
    git -C $imgSrc gc --prune=now
    git -C $imgSrc count-objects -vH
}

Write-Host "==> [2/4] Pushing buyu-server..." -ForegroundColor Cyan
& git -C (Join-Path $root "buyu-server") @gitArgs push -u origin main

Write-Host "==> [3/4] Pushing buyu-client..." -ForegroundColor Cyan
& git -C (Join-Path $root "buyu-client") @gitArgs push -u origin main

Write-Host "==> [4/4] Pushing parent umbrella repo buyu..." -ForegroundColor Cyan
& git -C $root @gitArgs push -u origin main

Write-Host "==> All repositories pushed cleanly!" -ForegroundColor Green
