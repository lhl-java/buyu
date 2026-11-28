param(
    [string]$HttpAddr = ":8081",
    [string]$TcpAddr = ":19100",
    [string]$WsAddr = ":19101",
    [string]$PublicHost = "127.0.0.1"
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$srvDir = Join-Path $root "buyu-server\go\buyu_fishing"

Write-Host "==> Starting buyu_fishing multiplayer server (HTTP=$HttpAddr, TCP=$TcpAddr, WS=$WsAddr)..." -ForegroundColor Cyan
Push-Location $srvDir
try {
    go run ./cmd/buyu_fishing -http $HttpAddr -tcp $TcpAddr -ws $WsAddr -host $PublicHost
} finally {
    Pop-Location
}
