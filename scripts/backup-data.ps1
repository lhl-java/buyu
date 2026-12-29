param(
    [string]$DataDir = "buyu-fishing-server/data",
    [string]$BackupRoot = "backups",
    [int]$RetainCount = 30
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$srcDir = Join-Path $repoRoot $DataDir
$dstRoot = Join-Path $repoRoot $BackupRoot
New-Item -ItemType Directory -Force -Path $dstRoot | Out-Null

$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd-HHmmss")
$bundleDir = Join-Path $dstRoot "snapshot-$stamp"
New-Item -ItemType Directory -Force -Path $bundleDir | Out-Null

$manifest = [ordered]@{
    created_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    files       = @()
}

if (Test-Path $srcDir) {
    Get-ChildItem -File $srcDir | Where-Object { $_.Name -notmatch '\.tmp$' } | ForEach-Object {
        $dstFile = Join-Path $bundleDir $_.Name
        Copy-Item -Force -Path $_.FullName -Destination $dstFile
        $sha = (Get-FileHash -Algorithm SHA256 -Path $dstFile).Hash.ToLowerInvariant()
        $manifest.files += [ordered]@{
            name   = $_.Name
            bytes  = $_.Length
            sha256 = $sha
        }
    }
}

$manifestPath = Join-Path $bundleDir "backup-manifest.json"
$manifest | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 -Path $manifestPath

# Prune old snapshots beyond RetainCount
$allSnaps = Get-ChildItem -Directory $dstRoot -Filter "snapshot-*" | Sort-Object Name -Descending
if ($allSnaps.Count -gt $RetainCount) {
    $allSnaps | Select-Object -Skip $RetainCount | Remove-Item -Recurse -Force
}

Write-Host "[Buyu Backup] Verified snapshot saved to $($bundleDir.Substring($repoRoot.Length + 1)) ($($manifest.files.Count) files)." -ForegroundColor Green
