param(
    [Alias("GameTheme")]
    [ValidateSet("dao_q", "coc_cartoon", "native", "all")]
    [string]$DefaultTheme,
    [ValidateSet("landscape", "portrait", "both")]
    [string]$Orientation,
    [ValidateSet("WebGL", "Win64")]
    [string]$Target = "WebGL",
    [string]$UnityExe = $env:UNITY_EDITOR_PATH,
    [switch]$Locked,
    [switch]$PlayMode,
    [switch]$Practice
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $UnityExe) {
    $version = ((Get-Content (Join-Path $root "buyu-client/ProjectSettings/ProjectVersion.txt") -First 1) -split " ")[1]
    $folders = @()
    if ($env:UNITY_HUB_EDITOR_ROOT) { $folders += $env:UNITY_HUB_EDITOR_ROOT }
    if ($env:ProgramFiles) { $folders += Join-Path $env:ProgramFiles "Unity/Hub/Editor" }
    foreach ($drive in Get-PSDrive -PSProvider FileSystem) {
        $folders += Join-Path $drive.Root "Unity Hub"
    }
    $candidates = foreach ($folder in $folders) {
        if (-not (Test-Path -LiteralPath $folder)) { continue }
        Get-ChildItem -LiteralPath $folder -Directory -Filter '7000.*' |
            Sort-Object -Property @{Expression={ $_.Name -eq $version }; Descending=$true}, @{Expression='Name'; Descending=$true}
    }
    foreach ($editor in $candidates) {
        $exe = Join-Path $editor.FullName "Editor/Unity.exe"
        if (-not (Test-Path -LiteralPath $exe)) { continue }
        if (-not $PlayMode -and $Target -eq 'WebGL' -and -not (Test-Path -LiteralPath (Join-Path $editor.FullName 'Editor/Data/PlaybackEngines/WebGLSupport'))) { continue }
        $UnityExe = $exe
        break
    }
}
if (-not $UnityExe) { throw "Unity with $Target support missing. Set UNITY_EDITOR_PATH." }
$cfgPath = Join-Path $root 'config/theme_build_config.json'
$cfg = Get-Content -LiteralPath $cfgPath -Raw | ConvertFrom-Json
$effectiveTheme = if ($DefaultTheme -and $DefaultTheme -ne 'all') { $DefaultTheme } else { $cfg.default_theme }
$effectiveOrient = if ($Orientation) { $Orientation } else { $cfg.orientation }
$allowSwitch = if ($Locked) { $false } else { [bool]$cfg.allow_runtime_theme_switch }
Write-Host "[ThemeBuild] Priority default_theme=$effectiveTheme | orientation=$effectiveOrient | allow_runtime_theme_switch=$allowSwitch (config: config/theme_build_config.json)"

$arguments = @('-B', (Join-Path $PSScriptRoot 'build_packaged_player.py'), '--unity', $UnityExe, '--target', $Target)
if ($DefaultTheme -and $DefaultTheme -ne 'all') { $arguments += @('--default-theme', $DefaultTheme) }
if ($Orientation) { $arguments += @('--orientation', $Orientation) }
if ($Locked) { $arguments += '--locked' }
if ($PlayMode) { $arguments += '--playmode' }
if ($Practice) { $arguments += '--practice' }
& python @arguments
if ($LASTEXITCODE -ne 0) { throw "Build or release check failed ($LASTEXITCODE). See logs/ and the reported package size." }
