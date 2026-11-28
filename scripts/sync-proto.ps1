param(
    [string]$ProtocPath = "protoc"
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$protoRoot = Join-Path $root "buyu-server\proto"
$fishingProtoDir = Join-Path $protoRoot "fishing"
$goOutDir = Join-Path $root "buyu-server\go\buyu_fishing\pb"
$clientOutDir = Join-Path $root "buyu-client\Assets\Scripts\Proto\Generated\Fishing"

if (-not (Test-Path $fishingProtoDir)) {
    throw "Fishing proto directory not found: $fishingProtoDir"
}

$protoc = Get-Command $ProtocPath -ErrorAction SilentlyContinue
if (-not $protoc) {
    throw "protoc not found in PATH. Install protoc or pass -ProtocPath."
}

New-Item -ItemType Directory -Force $goOutDir, $clientOutDir | Out-Null
$protoFiles = Get-ChildItem -Path $fishingProtoDir -Filter "*.proto" -File
if ($protoFiles.Count -eq 0) {
    Write-Host "No .proto files found under $fishingProtoDir" -ForegroundColor Yellow
    exit 0
}

Write-Host "==> Generating Unity C# protos -> $clientOutDir" -ForegroundColor Cyan
$csArgs = @("-I=$protoRoot", "--csharp_out=$clientOutDir") + ($protoFiles | ForEach-Object { $_.FullName })
& $ProtocPath @csArgs
if ($LASTEXITCODE -ne 0) { throw "protoc C# generation failed ($LASTEXITCODE)" }

$goBin = Join-Path (go env GOPATH) "bin"
if (Test-Path $goBin) { $env:PATH = "$goBin;$env:PATH" }
if (Get-Command protoc-gen-go -ErrorAction SilentlyContinue) {
    Write-Host "==> Generating Go protos -> $goOutDir" -ForegroundColor Cyan
    $goArgs = @("-I=$fishingProtoDir", "--go_out=$goOutDir", "--go_opt=paths=source_relative") + ($protoFiles | ForEach-Object { $_.FullName })
    & $ProtocPath @goArgs
    if ($LASTEXITCODE -ne 0) { throw "protoc Go generation failed ($LASTEXITCODE)" }
} else {
    Write-Host "==> Skipping Go proto generation (protoc-gen-go not found in PATH/GOPATH)" -ForegroundColor Yellow
}

Write-Host "==> Proto sync complete ($($protoFiles.Count) file(s))." -ForegroundColor Green
