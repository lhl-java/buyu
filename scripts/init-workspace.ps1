param(
    [switch]$RuntimeArtOnly,
    [switch]$InitServerThirdParty,
    [switch]$BypassLocalProxy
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

Write-Host "==> Initializing all 4 top-level submodules..." -ForegroundColor Cyan
$env:GIT_LFS_SKIP_SMUDGE = "1"
try {
    & git -C $root @gitArgs submodule sync --recursive
    & git -C $root @gitArgs submodule update --init --filter=tree:0 buyu-image buyu-client buyu-fishing-server buyu-server
} finally {
    Remove-Item Env:\GIT_LFS_SKIP_SMUDGE -ErrorAction SilentlyContinue
}

$serverDir = Join-Path $root "buyu-server"
$existingUpstream = git -C $serverDir remote 2>$null | Where-Object { $_ -eq "upstream" }
if (-not $existingUpstream) {
    git -C $serverDir remote add upstream https://github.com/luyuan-cpp/xuanming-server-mmo.git
}

Write-Host "==> Pulling Git LFS assets for buyu-image..." -ForegroundColor Cyan
$imageDir = Join-Path $root "buyu-image"
git -C $imageDir lfs install --local
if ($RuntimeArtOnly) {
    & git -C $imageDir @gitArgs lfs pull --include="buyu-image/assets/**,buyu-image/designs/ui/**"
} else {
    & git -C $imageDir @gitArgs lfs pull
}

$clientDir = Join-Path $root "buyu-client"
git -C $clientDir lfs install --local
& git -C $clientDir @gitArgs lfs pull

if ($InitServerThirdParty) {
    Write-Host "==> Shallow-initializing buyu-server third_party C++ submodules (--depth 1)..." -ForegroundColor Cyan
    & git -C $serverDir @gitArgs submodule update --init --depth 1 --recursive
}

Write-Host "==> Workspace initialization complete." -ForegroundColor Green
