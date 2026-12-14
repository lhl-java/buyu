param(
    [string]$HttpAddr = ":8081",
    [string]$TcpAddr = ":19100",
    [string]$WsAddr = ":19101",
    [string]$PublicHost = "127.0.0.1",
    [switch]$WsTls,
    [string]$PlatformUrl = "",
    # Local dev by default; pass -Production with env BUYU_TICKET_SECRET / BUYU_INTERNAL_KEY set for real deployments.
    [switch]$Production
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$srvDir = Join-Path $root "buyu-fishing-server"

function Resolve-BindableAddr {
    param(
        [string]$PreferredAddr,
        [int[]]$FallbackPorts,
        [int[]]$UsedPorts
    )
    $parts = $PreferredAddr.Split(':')
    $hostPrefix = if ($parts.Length -ge 2) { ($parts[0..($parts.Length - 2)] -join ':') } else { "" }
    $preferredPort = [int]$parts[$parts.Length - 1]
    $candidates = @($preferredPort) + $FallbackPorts
    foreach ($p in $candidates) {
        if ($UsedPorts -contains $p) { continue }
        $listener = $null
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $p)
            $listener.Start()
            $listener.Stop()
            return @{ Addr = "${hostPrefix}:${p}"; Port = $p; Fallback = ($p -ne $preferredPort) }
        } catch {
            if ($listener) { try { $listener.Stop() } catch {} }
        }
    }
    throw "No bindable TCP port found for $PreferredAddr"
}

$used = @()
$tcpRes = Resolve-BindableAddr -PreferredAddr $TcpAddr -FallbackPorts @(29100, 39100, 29110, 0) -UsedPorts $used
$used += $tcpRes.Port
$wsRes = Resolve-BindableAddr -PreferredAddr $WsAddr -FallbackPorts @(29101, 39101, 29111, 0) -UsedPorts $used
$TcpAddr = $tcpRes.Addr
$WsAddr = $wsRes.Addr
if ($tcpRes.Fallback -or $wsRes.Fallback) {
    Write-Host "==> Note: default battle port was reserved by Windows/Hyper-V; auto-switched to TCP=$TcpAddr, WS=$WsAddr (clients discover ports dynamically from HTTP $HttpAddr)." -ForegroundColor Yellow
}

$args = @("run", "./cmd/buyu_fishing", "-http", $HttpAddr, "-tcp", $TcpAddr, "-ws", $WsAddr, "-host", $PublicHost)
if ($WsTls) { $args += "-ws-tls" }
if ($PlatformUrl) { $args += @("-platform-url", $PlatformUrl) }
if (-not $Production) { $args += "-dev" }

Write-Host "==> Starting standalone buyu-fishing-server (HTTP=$HttpAddr, TCP=$TcpAddr, WS=$WsAddr)..." -ForegroundColor Cyan
Push-Location $srvDir
try {
    & go @args
} finally {
    Pop-Location
}
