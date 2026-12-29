param(
    [switch]$BypassLocalProxy = $true
)

$ErrorActionPreference = 'Stop'
$env:GCM_INTERACTIVE = 'never'
$env:GIT_TERMINAL_PROMPT = '0'
$root = Split-Path -Parent $PSScriptRoot

$gitArgs = @(
    "-c", "credential.username=lhl-java",
    "-c", "http.version=HTTP/1.1",
    "-c", "lfs.activitytimeout=45",
    "-c", "lfs.concurrenttransfers=8"
)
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

Write-Host "==> [1/5] Pushing buyu-image (Git LFS art submodule)..." -ForegroundColor Cyan
& git -C (Join-Path $root "buyu-image") @gitArgs push -u origin main
if ($LASTEXITCODE -ne 0) { throw "buyu-image push failed" }

Write-Host "==> [2/5] Pushing independent buyu-fishing-server..." -ForegroundColor Cyan
& git -C (Join-Path $root "buyu-fishing-server") @gitArgs push -u origin main
if ($LASTEXITCODE -ne 0) { throw "buyu-fishing-server push failed" }

Write-Host "==> [3/5] Pushing buyu-client (multi-platform Unity client)..." -ForegroundColor Cyan
& git -C (Join-Path $root "buyu-client") @gitArgs push -u origin main
if ($LASTEXITCODE -ne 0) { throw "buyu-client push failed" }

Write-Host "==> [4/5] Pushing pure buyu-server fork..." -ForegroundColor Cyan
& git -C (Join-Path $root "buyu-server") @gitArgs push -u origin main
if ($LASTEXITCODE -ne 0) { throw "buyu-server push failed" }

Write-Host "==> [5/5] Pushing parent umbrella repo buyu..." -ForegroundColor Cyan
& git -C $root @gitArgs push -u origin main
if ($LASTEXITCODE -ne 0) { throw "buyu umbrella push failed" }

Write-Host "==> All 5 repositories pushed cleanly (zero force-push, 100% repo-relative)!" -ForegroundColor Green
