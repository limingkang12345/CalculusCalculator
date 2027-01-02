param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$BuildDir = "",
    [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"
if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Split-Path -Parent $ScriptDir
if (-not $BuildDir) { $BuildDir = Join-Path $SrcDir "build" }
if (-not $OutDir) { $OutDir = Join-Path $SrcDir "release" }

$sevenZip = Join-Path $env:ProgramFiles "7-Zip\7z.exe"
if (-not (Test-Path -LiteralPath $sevenZip)) {
    $cmd = Get-Command 7z -ErrorAction SilentlyContinue
    if (-not $cmd) {
        Write-Host "错误: 未找到 7z.exe" -ForegroundColor Red
        exit 1
    }
    $sevenZip = $cmd.Source
}

if (-not (Test-Path -LiteralPath $BuildDir)) {
    Write-Host "错误: 构建目录不存在: $BuildDir" -ForegroundColor Red
    exit 1
}
$distDir = Get-ChildItem -LiteralPath $BuildDir -Directory -Filter "exe.win-amd64-*" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $distDir) {
    Write-Host "错误: $BuildDir 下未找到 exe.win-amd64-* 目录" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path -LiteralPath (Join-Path $distDir.FullName "CalculusCalculator.exe"))) {
    Write-Host "错误: $($distDir.FullName) 下未找到 CalculusCalculator.exe" -ForegroundColor Red
    exit 1
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$archive = Join-Path $OutDir "CalculusCalculator-v$Version-win-cx_freeze.7z"
if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive -Force }

Write-Host "压缩: $($distDir.FullName) -> $archive" -ForegroundColor Cyan
Push-Location -LiteralPath $distDir.FullName
try {
    & $sevenZip a -t7z $archive ".\*" -m0=lzma2 -mx=9 -mfb=273 -md=128m -ms=on "-mmt=$([Environment]::ProcessorCount)"
    if ($LASTEXITCODE -ne 0) { throw "7z 压缩失败，退出码 $LASTEXITCODE" }
} finally {
    Pop-Location
}

$size = [math]::Round((Get-Item -LiteralPath $archive).Length / 1MB, 1)
Write-Host "已生成: $archive ($size MB)" -ForegroundColor Green
