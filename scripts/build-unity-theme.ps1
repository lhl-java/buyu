param(
    [ValidateSet("dao_q", "coc_cartoon", "native", "all")]
    [string]$GameTheme = "dao_q",
    [ValidateSet("landscape", "portrait", "both")]
    [string]$Orientation = "both",
    [ValidateSet("WebGL", "Win64")]
    [string]$Target = "WebGL",
    [string]$UnityExe = $env:UNITY_EDITOR_PATH
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$projectDir = Join-Path $repoRoot "buyu-client"

if ([string]::IsNullOrWhiteSpace($UnityExe) -or -not (Test-Path $UnityExe)) {
    $candidates = @(
        "C:\Program Files\Unity\Hub\Editor\7000.0.0a23\Editor\Unity.exe",
        "C:\Program Files\Unity\Hub\Editor\7000.0.0a22\Editor\Unity.exe",
        "D:\Program Files\Unity\Hub\Editor\7000.0.0a23\Editor\Unity.exe",
        "D:\u3d\7000.0.0a23\Editor\Unity.exe",
        "D:\u3d\7000.0.0a22\Editor\Unity.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { $UnityExe = $c; break }
    }
}

if ([string]::IsNullOrWhiteSpace($UnityExe) -or -not (Test-Path $UnityExe)) {
    throw "Unity 7000 Editor not found. Set UNITY_EDITOR_PATH."
}

$logDir = Join-Path $repoRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$logFile = Join-Path $logDir "build-${Target}-${GameTheme}-${Orientation}.log"

Write-Host "==> Building Buyu ($Target | -GameTheme $GameTheme | -Orientation $Orientation) via $UnityExe ..." -ForegroundColor Cyan

$unityArgs = @(
    "-batchmode",
    "-quit",
    "-projectPath", $projectDir,
    "-executeMethod", "BuyuClient.Editor.BuyuPlatformBuildTools.BuildFromCommandLine",
    "-GameTheme", $GameTheme,
    "-Orientation", $Orientation,
    "-BuildTargetName", $Target,
    "-logFile", $logFile
)
$proc = Start-Process -FilePath $UnityExe -ArgumentList $unityArgs -Wait -PassThru -NoNewWindow

if ($proc.ExitCode -ne 0) {
    $tail = if (Test-Path $logFile) { (Get-Content $logFile -Tail 40) -join "`n" } else { "No log" }
    throw "Unity build exited with code $($proc.ExitCode).`n$tail"
}

if ($Target -eq "WebGL") {
    $outWebDir = Join-Path $repoRoot "dist\webgl-$GameTheme"
    $buildSub = Join-Path $outWebDir "Build"
    if (-not (Test-Path $buildSub)) {
        throw "Expected WebGL Build output directory missing: $buildSub"
    }
    $firstPkgBytes = (Get-ChildItem -Recurse -File $outWebDir | Measure-Object -Property Length -Sum).Sum
    $firstPkgMiB = [Math]::Round($firstPkgBytes / 1MB, 3)
    Write-Host "==> WebGL First Package Size ($GameTheme / $Orientation): $firstPkgMiB MiB ($firstPkgBytes bytes)" -ForegroundColor Green
    if ($firstPkgBytes -gt (4 * 1024 * 1024)) {
        throw "WebGL first package exceeded 4 MiB hard gate ($firstPkgMiB MiB > 4.000 MiB)!"
    }
}

Write-Host "==> Build SUCCEEDED ($Target | Theme=$GameTheme | Orientation=$Orientation)." -ForegroundColor Green
