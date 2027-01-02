param(
    [ValidateSet("standalone", "onefile")]
    [string]$Mode = "standalone",

    [string]$SrcDir = "",
    [string]$PythonExe = "",
    [string]$OutputDir = "",

    [switch]$Clean,
    [int]$Jobs = 0,
    [switch]$LTO,
    [switch]$Installer,
    [string]$InstallerName = "CalculusCalculator-Installer.exe",
    [string]$Extra = ""
)

$ErrorActionPreference = "Stop"
if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$StageWatch = [System.Diagnostics.Stopwatch]::StartNew()
$StageTimes = @()
function Save-Stage($name) {
    $StageWatch.Stop()
    $seconds = [math]::Round($StageWatch.Elapsed.TotalSeconds, 2)
    $script:StageTimes += [pscustomobject]@{ Stage = $name; Seconds = $seconds }
    Write-Host ("  本阶段耗时: {0:N2} s" -f $seconds) -ForegroundColor DarkGray
    $StageWatch.Restart()
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $SrcDir) { $SrcDir = Split-Path -Parent $ScriptDir }
$SrcDir = (Resolve-Path -LiteralPath $SrcDir).Path
if (-not $PythonExe) {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        Write-Host "错误: 未找到 python，请用 -PythonExe 指定解释器" -ForegroundColor Red
        exit 1
    }
    $PythonExe = $pythonCmd.Source
}
if (-not $OutputDir) { $OutputDir = Join-Path $SrcDir "build" }
if ($Jobs -le 0) { $Jobs = [Environment]::ProcessorCount }

$EntryScript = Join-Path $SrcDir "run.py"
$IconFile = Join-Path $SrcDir "favicon.ico"
$OutputName = "CalculusCalculator"

$VersionFile = Join-Path $SrcDir "infra\settings.py"
$AppVersion = $null
if (Test-Path -LiteralPath $VersionFile) {
    $versionText = Get-Content -LiteralPath $VersionFile -Raw -Encoding UTF8
    if ($versionText -match 'APP_VERSION\s*=\s*"([^"]+)"') { $AppVersion = $Matches[1] }
}
if (-not $AppVersion) {
    Write-Host "错误: 无法从 $VersionFile 读取 APP_VERSION" -ForegroundColor Red
    exit 1
}

$HostBackend = if ($env:OS -eq "Windows_NT") { "win" } else { "linux" }
$OtherBackend = if ($HostBackend -eq "win") { "linux" } else { "win" }

$MingwBin = if ($env:MINGW_ROOT) { $env:MINGW_ROOT } else {
    @("C:\mingw64\bin", "C:\msys64\mingw64\bin") |
        Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  CalculusCalculator v$AppVersion - Nuitka 编译 ($Mode)" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

Write-Host "[1/5] 检查 Python 环境..." -ForegroundColor Yellow
Write-Host "  Python     : $PythonExe" -ForegroundColor Green
Write-Host "  源码目录   : $SrcDir" -ForegroundColor Green
Write-Host "  输出目录   : $OutputDir" -ForegroundColor Green
Write-Host "  并行任务   : $Jobs" -ForegroundColor Green

$nuitkaCheck = & $PythonExe -c "import nuitka; print(getattr(nuitka, '__version__', 'unknown'))" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "错误: Nuitka 未安装" -ForegroundColor Red
    exit 1
}
Write-Host "  Nuitka     : $nuitkaCheck" -ForegroundColor Green

if (-not (Test-Path -LiteralPath $EntryScript)) {
    Write-Host "错误: 找不到入口脚本: $EntryScript" -ForegroundColor Red
    exit 1
}
Write-Host "  入口脚本   : $EntryScript" -ForegroundColor Green
Save-Stage "1-环境检查"

Write-Host "[2/5] 检查 ccache..." -ForegroundColor Yellow
$ccacheCmd = Get-Command ccache -ErrorAction SilentlyContinue
if ($ccacheCmd) {
    Write-Host "  ccache     : $($ccacheCmd.Source) (由 Nuitka 自动使用)" -ForegroundColor Green
} else {
    Write-Host "  ccache     : 未预装，Nuitka 将按需自动下载到自身缓存" -ForegroundColor DarkYellow
}
Save-Stage "2-ccache 检查"

Write-Host "[3/5] 检查依赖模块..." -ForegroundColor Yellow
$deps = @("PySide6", "sympy", "matplotlib", "qdarktheme", "latex2sympy2_extended")
if ($HostBackend -eq "win") { $deps += "qtwebview2" }
foreach ($dep in $deps) {
    $ver = & $PythonExe -c "import $dep; print(getattr($dep, '__version__', 'ok'))" 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  $dep`: $ver" -ForegroundColor Green
    } else {
        Write-Host "  $dep`: 未安装!" -ForegroundColor Red
        exit 1
    }
}
Save-Stage "3-依赖检查"

if ($Clean) {
    Write-Host "[4/5] 清理旧编译产物..." -ForegroundColor Yellow
    $targets = @(
        $OutputDir,
        (Join-Path $SrcDir "__pycache__"),
        (Join-Path $SrcDir "CalculusCalculator.dist"),
        (Join-Path $SrcDir "CalculusCalculator.build"),
        (Join-Path $SrcDir "CalculusCalculator.onefile-build")
    )
    foreach ($target in $targets) {
        if (Test-Path -LiteralPath $target) {
            Remove-Item -LiteralPath $target -Recurse -Force
            Write-Host "  已删除: $target" -ForegroundColor Green
        }
    }
} else {
    Write-Host "[4/5] 跳过清理 (使用 -Clean 可清理)" -ForegroundColor DarkYellow
}
Save-Stage "4-清理旧产物"

Write-Host ""
Write-Host "[5/5] 开始 Nuitka 编译..." -ForegroundColor Yellow
Write-Host ""

$nuitkaArgs = @(
    "--mingw64",
    "--assume-yes-for-downloads",
    "--windows-console-mode=disable",
    "--enable-plugin=pyside6",
    "--include-qt-plugins=imageformats,iconengines",
    "--include-package=app",
    "--include-package=ui",
    "--include-package=core",
    "--include-package=infra",
    "--include-package=expr_calculator",
    "--nofollow-import-to=infra.webview.$OtherBackend",
    "--nofollow-import-to=sympy.*.tests",
    "--nofollow-import-to=sympy.*.benchmarks",
    "--nofollow-import-to=PySide6.QtWebEngineWidgets",
    "--nofollow-import-to=PySide6.QtWebEngineCore",
    "--nofollow-import-to=PySide6.QtWebEngineQuick",
    "--nofollow-import-to=sympy.vector",
    "--nofollow-import-to=sympy.vector.*",
    "--nofollow-import-to=sympy.codegen",
    "--nofollow-import-to=sympy.codegen.*",
    "--nofollow-import-to=sympy.categories",
    "--nofollow-import-to=sympy.categories.*",
    "--nofollow-import-to=sympy.plotting.pygletplot.*",
    "--nofollow-import-to=sympy.printing.c",
    "--nofollow-import-to=sympy.printing.cxx",
    "--nofollow-import-to=sympy.printing.fortran",
    "--nofollow-import-to=sympy.printing.pytorch",
    "--nofollow-import-to=sympy.printing.rust",
    "--nofollow-import-to=sympy.printing.tensorflow",
    "--nofollow-import-to=sympy.assumptions.facts",
    "--nofollow-import-to=sympy.assumptions.handlers",
    "--nofollow-import-to=sympy.assumptions.handlers.*",
    "--nofollow-import-to=sympy.assumptions.lra_satask",
    "--nofollow-import-to=sympy.assumptions.predicates",
    "--nofollow-import-to=sympy.assumptions.predicates.*",
    "--nofollow-import-to=sympy.assumptions.satask",
    "--nofollow-import-to=sympy.assumptions.sathandlers",
    "--nofollow-import-to=sympy.combinatorics.coset_table",
    "--nofollow-import-to=sympy.combinatorics.fp_groups",
    "--nofollow-import-to=sympy.combinatorics.galois",
    "--nofollow-import-to=sympy.combinatorics.homomorphisms",
    "--nofollow-import-to=sympy.combinatorics.rewritingsystem",
    "--nofollow-import-to=sympy.combinatorics.rewritingsystem_fsm",
    "--nofollow-import-to=sympy.combinatorics.testutil",
    "--nofollow-import-to=sympy.tensor.array.array_derivatives",
    "--nofollow-import-to=sympy.tensor.array.expressions",
    "--nofollow-import-to=sympy.tensor.array.expressions.*",
    "--nofollow-import-to=sympy.matrices.expressions.applyfunc",
    "--nofollow-import-to=sympy.matrices.expressions.factorizations",
    "--nofollow-import-to=sympy.matrices.expressions.fourier",
    "--nofollow-import-to=sympy.matrices.normalforms",
    "--nofollow-import-to=sympy.polys.dispersion",
    "--nofollow-import-to=sympy.polys.distributedmodules",
    "--nofollow-import-to=sympy.polys.domains.quotientring",
    "--nofollow-import-to=sympy.polys.matrices._dfm",
    "--nofollow-import-to=sympy.polys.polymatrix",
    "--nofollow-import-to=sympy.physics.control",
    "--nofollow-import-to=sympy.physics.control.*",
    "--nofollow-import-to=sympy.logic.algorithms",
    "--nofollow-import-to=sympy.logic.algorithms.*",
    "--nofollow-import-to=sympy.sets.handlers.add",
    "--nofollow-import-to=sympy.sets.handlers.mul",
    "--nofollow-import-to=sympy.sets.handlers.power",
    "--nofollow-import-to=sympy.integrals.prde",
    "--nofollow-import-to=sympy.integrals.rde",
    "--nofollow-import-to=sympy.concrete.delta",
    "--nofollow-import-to=sympy.discrete.recurrences",
    "--output-dir=$OutputDir",
    "--output-filename=$OutputName",
    "--include-module=matplotlib.backends.backend_agg",
    "--include-module=matplotlib.backends.backend_svg",
    "--company-name=LiMingkang",
    "--product-name=CalculusCalculator",
    "--file-version=$AppVersion",
    "--product-version=$AppVersion",
    "--file-description=CalculusCalculator-v$AppVersion",
    "--copyright=GPL-v3",
    "--jobs=$Jobs"
)

if ($Mode -eq "standalone") {
    $nuitkaArgs = @("--standalone") + $nuitkaArgs
} else {
    $nuitkaArgs = @("--onefile") + $nuitkaArgs
}

if ($Installer) {
    $nuitkaArgs += "--windows-create-installer"
    $nuitkaArgs += "--windows-installer-output=$InstallerName"
}

if (Test-Path -LiteralPath $IconFile) {
    $nuitkaArgs += "--windows-icon-from-ico=$IconFile"
    $nuitkaArgs += "--include-data-files=$IconFile=favicon.ico"
}

if ($LTO) { $nuitkaArgs += "--lto=yes" } else { $nuitkaArgs += "--lto=no" }

if ($Extra) {
    $extraTokens = $Extra -split ' ' | Where-Object { $_ -ne '' }
    $nuitkaArgs += $extraTokens
}

function Get-ModuleNames($dir, $prefix) {
    if (-not (Test-Path -LiteralPath $dir)) { return }
    Get-ChildItem -LiteralPath $dir -Filter "*.py" -File | ForEach-Object {
        if ($_.BaseName -ne "__init__") { "$prefix.$($_.BaseName)" }
    }
    Get-ChildItem -LiteralPath $dir -Directory | Where-Object { $_.Name -ne "__pycache__" } | ForEach-Object {
        Get-ModuleNames $_.FullName "$prefix.$($_.Name)"
    }
}

$allModules = @()
foreach ($pkg in @("app", "core", "infra", "ui", "expr_calculator")) {
    $allModules += Get-ModuleNames (Join-Path $SrcDir $pkg) $pkg
}
$allModules = @($allModules | Where-Object { $_ -ne "infra.webview.$OtherBackend" })
foreach ($mod in $allModules) {
    $nuitkaArgs += "--include-module=$mod"
}
Write-Host "  已添加 $($allModules.Count) 个显式模块（已排除 infra.webview.$OtherBackend）。" -ForegroundColor Green

foreach ($resource in @("blockly", "assets", "i18n")) {
    $resourcePath = Join-Path $SrcDir $resource
    if (Test-Path -LiteralPath $resourcePath) {
        $nuitkaArgs += "--include-data-dir=$resourcePath=$resource"
    } else {
        Write-Host "  警告: 资源目录不存在: $resourcePath" -ForegroundColor DarkYellow
    }
}

$pageDir = Join-Path $SrcDir "expr_calculator\canvas\page"
if (Test-Path -LiteralPath $pageDir) {
    $nuitkaArgs += "--include-data-dir=$pageDir=expr_calculator/canvas/page"
} else {
    Write-Host "  警告: 画布页面模板目录不存在: $pageDir" -ForegroundColor DarkYellow
}

if ($MingwBin -and (Test-Path -LiteralPath $MingwBin)) {
    $env:PATH = "$MingwBin;$env:PATH"
    Write-Host "  编译器     : $MingwBin" -ForegroundColor Green
} else {
    Write-Host "  编译器     : 未找到本地 MinGW，Nuitka 将自动下载" -ForegroundColor DarkYellow
}

$nuitkaArgs += "run.py"

Write-Host "命令: & `"$PythonExe`" -m nuitka $($nuitkaArgs -join ' ')" -ForegroundColor DarkGray
Write-Host ""

Push-Location -LiteralPath $SrcDir
$prevUnbuffered = $env:PYTHONUNBUFFERED
$env:PYTHONUNBUFFERED = "1"
$nuitkaExit = 1
try {
    & $PythonExe -m nuitka @nuitkaArgs
    $nuitkaExit = $LASTEXITCODE
} finally {
    if ($null -eq $prevUnbuffered) {
        Remove-Item Env:PYTHONUNBUFFERED -ErrorAction SilentlyContinue
    } else {
        $env:PYTHONUNBUFFERED = $prevUnbuffered
    }
    Pop-Location
}
Save-Stage "5-Nuitka 编译与安装程序"

if ($nuitkaExit -ne 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "  编译失败! 退出码: $nuitkaExit" -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "  各阶段用时:" -ForegroundColor Yellow
    foreach ($item in $StageTimes) {
        Write-Host ("    {0,-24} {1,9:N2} s" -f $item.Stage, $item.Seconds) -ForegroundColor Yellow
    }
    exit 1
}

if ($Mode -eq "onefile") {
    $distDir = $OutputDir
    $exePath = Join-Path $OutputDir "$OutputName.exe"
} else {
    $distDir = Join-Path $OutputDir "run.dist"
    if (-not (Test-Path -LiteralPath $distDir)) {
        $candidate = Get-ChildItem -LiteralPath $OutputDir -Directory -Filter "*.dist" -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($candidate) { $distDir = $candidate.FullName }
    }
    $exePath = Join-Path $distDir "$OutputName.exe"
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  编译成功!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host "  输出位置: $distDir" -ForegroundColor White
Write-Host "  可执行文件: $exePath" -ForegroundColor White

if ($Installer) {
    $installerItem = $null
    $namedInstaller = Join-Path $OutputDir $InstallerName
    if (Test-Path -LiteralPath $namedInstaller) {
        $installerItem = Get-Item -LiteralPath $namedInstaller
    } elseif (Test-Path -LiteralPath $OutputDir) {
        $installerItem = Get-ChildItem -LiteralPath $OutputDir -Filter "*-setup.exe" -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
    }
    if ($installerItem) {
        Write-Host "  安装程序: $($installerItem.FullName)" -ForegroundColor White
    } else {
        Write-Host "  [提示] 未在 $OutputDir 找到安装程序 $InstallerName" -ForegroundColor DarkYellow
    }
}
Write-Host ""
Write-Host "  各阶段用时:" -ForegroundColor Yellow
$totalSeconds = 0.0
foreach ($item in $StageTimes) {
    $totalSeconds += $item.Seconds
    Write-Host ("    {0,-24} {1,9:N2} s" -f $item.Stage, $item.Seconds) -ForegroundColor Yellow
}
Write-Host ("    {0,-24} {1,9:N2} s" -f "合计", $totalSeconds) -ForegroundColor Yellow
Write-Host ""
