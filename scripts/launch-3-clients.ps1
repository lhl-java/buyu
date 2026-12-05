param(
    [int]$Count = 3,
    [string]$ServerUrl = "http://127.0.0.1:8081",
    [int]$Width = 960,
    [int]$Height = 540
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root "dist\win64\BuyuClient.exe"

if (-not (Test-Path $exe)) {
    Write-Error "未找到 Windows 独立客户端：$exe 。请先在 Unity 中运行 Buyu -> Build -> Build Windows 64-bit Standalone Client。"
    exit 1
}

# Ensure buyu-fishing-server is running
$serverUp = $false
try {
    $resp = Invoke-WebRequest -Uri "$ServerUrl/healthz" -TimeoutSec 2 -UseBasicParsing
    if ($resp.StatusCode -eq 200) { $serverUp = $true }
} catch {}

if (-not $serverUp) {
    Write-Host "==> 未检测到本地服务器，正在新窗口自动启动 buyu-fishing-server..." -ForegroundColor Yellow
    $srvScript = Join-Path $PSScriptRoot "start-buyu-server.ps1"
    Start-Process -FilePath "pwsh" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $srvScript) -WindowStyle Minimized
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $resp = Invoke-WebRequest -Uri "$ServerUrl/healthz" -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -eq 200) { $serverUp = $true; break }
        } catch {}
    }
}

if (-not $serverUp) {
    Write-Warning "服务器在 15 秒内未响应 $ServerUrl/healthz，仍将继续启动客户端（可手动运行 scripts\start-buyu-server.ps1）。"
} else {
    Write-Host "==> 服务器已就绪：$ServerUrl" -ForegroundColor Green
}

$profiles = @(
    @{ Uid = 10001; Name = "青云渔仙"; Portrait = 0; Mute = $false; X = 20;  Y = 20  },
    @{ Uid = 10002; Name = "紫霞钓叟"; Portrait = 1; Mute = $true;  X = 990; Y = 20  },
    @{ Uid = 10003; Name = "碧海龙君"; Portrait = 2; Mute = $true;  X = 20;  Y = 580 },
    @{ Uid = 10004; Name = "东海仙童"; Portrait = 3; Mute = $true;  X = 990; Y = 580 }
)

$procs = @()
for ($i = 0; $i -lt [Math]::Min($Count, $profiles.Count); $i++) {
    $p = $profiles[$i]
    $cliArgs = @(
        "-screen-fullscreen", "0",
        "-screen-width", "$Width",
        "-screen-height", "$Height",
        "-buyu-server", $ServerUrl,
        "-buyu-uid", "$($p.Uid)",
        "-buyu-name", $p.Name,
        "-buyu-portrait", "$($p.Portrait)"
    )
    if ($p.Mute) { $cliArgs += "-buyu-mute" }
    Write-Host ("==> 启动客户端 #{0}: {1} (UID {2}) [{3}x{4}]" -f ($i + 1), $p.Name, $p.Uid, $Width, $Height) -ForegroundColor Cyan
    $proc = Start-Process -FilePath $exe -ArgumentList $cliArgs -PassThru
    $procs += @{ Proc = $proc; X = $p.X; Y = $p.Y; Name = $p.Name; Uid = $p.Uid }
    Start-Sleep -Milliseconds 600
}

# Gently tile the launched windows side-by-side once their main windows appear
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class BuyuWindowTiler {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool MoveWindow(IntPtr hWnd, int X, int Y, int nWidth, int nHeight, bool bRepaint);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern bool SetWindowText(IntPtr hWnd, string lpString);
}
"@ -ErrorAction SilentlyContinue

for ($attempt = 0; $attempt -lt 20; $attempt++) {
    $allMoved = $true
    foreach ($item in $procs) {
        if ($item.Moved) { continue }
        $item.Proc.Refresh()
        if ($item.Proc.MainWindowHandle -ne [IntPtr]::Zero) {
            [BuyuWindowTiler]::MoveWindow($item.Proc.MainWindowHandle, $item.X, $item.Y, $Width + 16, $Height + 39, $true) | Out-Null
            [BuyuWindowTiler]::SetWindowText($item.Proc.MainWindowHandle, "灵海仙渔 - $($item.Name) (UID $($item.Uid))") | Out-Null
            $item.Moved = $true
        } else {
            $allMoved = $false
        }
    }
    if ($allMoved) { break }
    Start-Sleep -Milliseconds 500
}

Write-Host "==> 已启动 $($procs.Count) 个独立客户端窗口！点击“踏入灵海仙港”即可 3 人同桌联机或参加公平赛事。" -ForegroundColor Green
