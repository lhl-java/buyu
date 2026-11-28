param(
    [string]$HttpAddr = ":8081",
    [string]$TcpAddr = ":19100",
    [string]$WsAddr = ":19101",
    [string]$PublicHost = "127.0.0.1",
    [switch]$WsTls,
    [string]$PlatformUrl = ""
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$srvDir = Join-Path $root "buyu-fishing-server"

$args = @("run", "./cmd/buyu_fishing", "-http", $HttpAddr, "-tcp", $TcpAddr, "-ws", $WsAddr, "-host", $PublicHost)
if ($WsTls) { $args += "-ws-tls" }
if ($PlatformUrl) { $args += @("-platform-url", $PlatformUrl) }

Write-Host "==> Starting standalone buyu-fishing-server (HTTP=$HttpAddr, TCP=$TcpAddr, WS=$WsAddr)..." -ForegroundColor Cyan
Push-Location $srvDir
try {
    & go @args
} finally {
    Pop-Location
}
