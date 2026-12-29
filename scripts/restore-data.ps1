param(
    [Parameter(Mandatory=$true)]
    [string]$SnapshotDir,
    [string]$DataDir = "buyu-fishing-server/data"
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$srcSnap = if ([System.IO.Path]::IsPathRooted($SnapshotDir)) { $SnapshotDir } else { Join-Path $repoRoot $SnapshotDir }
$manifestPath = Join-Path $srcSnap "backup-manifest.json"
if (-not (Test-Path $manifestPath)) {
    throw "Backup manifest missing: $manifestPath"
}

$manifest = Get-Content -Raw -Encoding UTF8 -Path $manifestPath | ConvertFrom-Json
foreach ($f in $manifest.files) {
    $fp = Join-Path $srcSnap $f.name
    if (-not (Test-Path $fp)) { throw "Missing backup file: $fp" }
    $sha = (Get-FileHash -Algorithm SHA256 -Path $fp).Hash.ToLowerInvariant()
    if ($sha -ne $f.sha256) { throw "SHA-256 checksum mismatch on $($f.name): expected $($f.sha256), got $sha" }
}

$dstDir = Join-Path $repoRoot $DataDir
New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
foreach ($f in $manifest.files) {
    Copy-Item -Force -Path (Join-Path $srcSnap $f.name) -Destination (Join-Path $dstDir $f.name)
}

Write-Host "[Buyu Restore] Checksums verified and $($manifest.files.Count) data files restored cleanly." -ForegroundColor Green
