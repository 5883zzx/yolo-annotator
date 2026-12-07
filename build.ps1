#requires -Version 5.1
<#
.SYNOPSIS
    Build the yolo-annotator onedir with a clean Python environment.

.DESCRIPTION
    Windows installer pipeline:
    S0 preflight, S1 clean venv, S2 PyInstaller application build and static
    assertions, S3 staging assembly + license generation, S4/S5 Inno Setup
    compile, publish and build-info.txt.

    The version comes from src/yolo_annotator/__init__.py (__version__).
    build/version_info.txt is generated here so the exe carries the same
    version as the installer and the artifact name.

.PARAMETER PipIndexUrl
    Package index for pip. Defaults to the official PyPI index.

.PARAMETER Force
    Replace an existing dist/yolo-annotator directory.

.PARAMETER SkipAppBuild
    Skip PyInstaller and only run assertions against the existing onedir.

.PARAMETER ReuseVenv
    Reuse build/venv instead of recreating it. The environment is still
    validated and requirements are re-applied.

.PARAMETER SkipEnv
    Skip venv creation and dependency installation. Use with -SkipAppBuild
    for assertion-only checks against an existing onedir.

.PARAMETER KeepStage
    Keep the failed temporary staging tree for inspection (passed to
    installer/build-stage.ps1). Successful staging is always kept for S4.

.EXAMPLE
    .\build.ps1

.EXAMPLE
    .\build.ps1 -Force -ReuseVenv
#>
[CmdletBinding()]
param(
    [string]$PipIndexUrl = "https://pypi.org/simple",
    [switch]$Force,
    [switch]$SkipAppBuild,
    [switch]$ReuseVenv,
    [switch]$SkipEnv,
    [switch]$KeepStage
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $RepoRoot

$BuildDir = Join-Path $RepoRoot "build"
$LogDir = Join-Path $BuildDir "logs"
$VenvDir = Join-Path $BuildDir "venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$DistDir = Join-Path $RepoRoot "dist"
$AppDir = Join-Path $DistDir "yolo-annotator"
$AppExe = Join-Path $AppDir "yolo-annotator.exe"
$VersionInfo = Join-Path $BuildDir "version_info.txt"
$SpecFile = Join-Path $RepoRoot "yolo-annotator.spec"
$WorkPath = Join-Path $BuildDir "pyinstaller"

$TranscriptStarted = $false
$AppVersion = $null

function Write-Step {
    param([string]$Name)
    Write-Host ""
    Write-Host "==> $Name" -ForegroundColor Cyan
}

function Stop-Build {
    param([string]$Message)
    Write-Host "ERROR: $Message" -ForegroundColor Red
    throw $Message
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir ("build-{0}.log" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
try {
    Start-Transcript -Path $LogFile -Force | Out-Null
    $TranscriptStarted = $true
} catch {
    Write-Warning "Could not start transcript: $($_.Exception.Message)"
}

try {
    Write-Step "S0 preflight"
    Write-Host "Repo: $RepoRoot"

    $gitCommit = "unknown"
    try {
        $gitCommit = ((& git rev-parse HEAD 2>$null) | Select-Object -First 1)
        if ($null -ne $gitCommit) { $gitCommit = $gitCommit.Trim() }
    } catch {
        $gitCommit = "unknown"
    }
    $gitDirty = $false
    try {
        $gitStatus = @(& git status --porcelain 2>$null)
        $gitDirty = ($gitStatus.Count -gt 0)
    } catch {
        $gitDirty = $false
    }
    Write-Host "Git commit: $gitCommit"
    Write-Host "Git dirty: $gitDirty"

    $required = @(
        "app.py",
        "src\yolo_annotator\__init__.py",
        "yolo-annotator.spec",
        "requirements.lock",
        "requirements-build.txt",
        "app.ico",
        "yolo11n.pt",
        "yolo11s.pt",
        "yolo11m.pt",
        "sample-data\01-街景.jpg",
        "sample-data\02-街景.jpg",
        "sample-data\03-空白.png",
        "sample-data\README.txt",
        "docs\使用说明.md",
        "LICENSE",
        "installer\build-stage.ps1",
        "installer\assert-stage.ps1",
        "installer\build-licenses.ps1",
        "installer\licenses\templates\THIRD-PARTY-NOTICES.template.txt",
        "installer\licenses\texts\AGPL-3.0.txt",
        "installer\licenses\texts\LGPL-3.0.txt",
        "installer\licenses\texts\GPL-3.0.txt",
        "installer\licenses\texts\Apache-2.0.txt",
        "installer\licenses\texts\PSF-PYTHON-3.12.txt",
        "installer\licenses\upstream\ultralytics-LICENSE.txt",
        "installer\licenses\upstream\opencv-python-LICENSE.txt",
        "installer\licenses\upstream\opencv-python-LICENSE-3RD-PARTY.txt"
    )
    $missing = @()
    foreach ($item in $required) {
        if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot $item))) {
            $missing += $item
        }
    }
    if ($missing.Count -gt 0) {
        Stop-Build ("Missing required inputs: " + ($missing -join ", ") + " (weights: run .\download_weights.ps1)")
    }

    # 本切片只产出 onedir，不需要 Inno；但后续 setup.exe（#32）需要它，先在预检里说清楚。
    $isccCandidates = @()
    if ($env:INNO_SETUP_HOME) { $isccCandidates += (Join-Path $env:INNO_SETUP_HOME "ISCC.exe") }
    $programFilesX86 = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
    foreach ($base in @($env:ProgramFiles, $programFilesX86)) {
        if (-not $base) { continue }
        foreach ($edition in @("Inno Setup 7", "Inno Setup 6")) {
            $isccCandidates += (Join-Path $base (Join-Path $edition "ISCC.exe"))
        }
    }
    $iscc = $isccCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $iscc) {
        $isccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($isccCommand) { $iscc = $isccCommand.Source }
    }
    if ($iscc) {
        Write-Host "Inno Setup: $iscc"
    } else {
        Write-Warning "Inno Setup (ISCC.exe) not found; the app-only build can proceed, but the final setup.exe (#32) requires Inno Setup 7.1.1."
    }

    $initPath = Join-Path $RepoRoot "src\yolo_annotator\__init__.py"
    $initText = Get-Content -LiteralPath $initPath -Raw
    if ($initText -notmatch '__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"') {
        Stop-Build "Could not parse __version__ from $initPath"
    }
    $AppVersion = $Matches[1]
    Write-Host "Version: $AppVersion"
    if ($AppVersion -ne "1.1.0") {
        Write-Warning "This ticket expects version 1.1.0; current __version__ is $AppVersion"
    }

    if (-not $SkipAppBuild) {
        if (Test-Path -LiteralPath $AppDir) {
            if (-not $Force) {
                Stop-Build "Target exists: $AppDir. Pass -Force to replace it."
            }
            Write-Host "Removing existing onedir: $AppDir"
            Remove-Item -LiteralPath $AppDir -Recurse -Force
        }
    } elseif (-not (Test-Path -LiteralPath $AppDir)) {
        Stop-Build "-SkipAppBuild was passed but $AppDir does not exist."
    }

    Write-Step "S1 environment"
    if (-not $SkipEnv) {
    if ($ReuseVenv -and (Test-Path -LiteralPath $VenvPython)) {
        Write-Host "Reusing venv: $VenvDir"
    } else {
        if (Test-Path -LiteralPath $VenvDir) {
            Write-Host "Removing old venv: $VenvDir"
            Remove-Item -LiteralPath $VenvDir -Recurse -Force
        }
        New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
        $py = Get-Command py -ErrorAction SilentlyContinue
        if ($null -ne $py) {
            & py -3.12 -m venv $VenvDir
        } else {
            & python -m venv $VenvDir
        }
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $VenvPython)) {
            Stop-Build "Could not create Python 3.12 venv at $VenvDir"
        }
    }

    $pipModule = Join-Path $VenvDir "Lib\site-packages\pip"
    if (-not (Test-Path -LiteralPath $pipModule)) {
        Write-Host "pip is missing from the build venv; running ensurepip"
        & $VenvPython -m ensurepip --upgrade --default-pip
        if ($LASTEXITCODE -ne 0) {
            Stop-Build "ensurepip failed with exit code $LASTEXITCODE"
        }
    }

    & $VenvPython -m pip install --disable-pip-version-check --no-input -r (Join-Path $RepoRoot "requirements.lock") -r (Join-Path $RepoRoot "requirements-build.txt") --index-url $PipIndexUrl
    if ($LASTEXITCODE -ne 0) {
        Stop-Build "pip install failed with exit code $LASTEXITCODE"
    }

    $pyVersion = (& $VenvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
    if ($pyVersion -ne "3.12") {
        Stop-Build "Expected Python 3.12 in build venv, got $pyVersion"
    }
    $cudaVersion = (& $VenvPython -c "import torch; print(torch.version.cuda)").Trim()
    if ($cudaVersion -ne "None") {
        Stop-Build "Expected CPU-only torch, got torch.version.cuda=$cudaVersion"
    }
    $pyinstallerVersion = (& $VenvPython -m PyInstaller --version).Trim()
    if ($pyinstallerVersion -ne "6.22.3") {
        Stop-Build "Expected PyInstaller 6.22.3, got $pyinstallerVersion"
    }
    } else {
        Write-Host "Skipping environment install (-SkipEnv)"
    }

    Write-Step "S2 application build"
    if (-not $SkipAppBuild) {
    $parts = $AppVersion.Split(".")
    $major = [int]$parts[0]
    $minor = [int]$parts[1]
    $patch = [int]$parts[2]
    $versionInfoText = @"
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($major, $minor, $patch, 0),
    prodvers=($major, $minor, $patch, 0),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', '5883zzx'),
        StringStruct('FileDescription', 'YOLO 批量预标注工具'),
        StringStruct('FileVersion', '$AppVersion'),
        StringStruct('InternalName', 'yolo-annotator'),
        StringStruct('OriginalFilename', 'yolo-annotator.exe'),
        StringStruct('ProductName', 'YOLO 批量预标注工具'),
        StringStruct('ProductVersion', '$AppVersion')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@
    $utf8Bom = New-Object System.Text.UTF8Encoding($true)
    [System.IO.File]::WriteAllText($VersionInfo, $versionInfoText, $utf8Bom)
    Write-Host "Wrote version info: $VersionInfo"

    & $VenvPython -m PyInstaller $SpecFile --noconfirm --clean --distpath $DistDir --workpath $WorkPath
    if ($LASTEXITCODE -ne 0) {
        Stop-Build "PyInstaller failed with exit code $LASTEXITCODE"
    }
    if (-not (Test-Path -LiteralPath $AppExe)) {
        Stop-Build "PyInstaller finished but $AppExe is missing"
    }
    } else {
        Write-Host "Skipping PyInstaller (-SkipAppBuild)"
    }

    Write-Step "Static assertions"
    $exeItem = Get-Item -LiteralPath $AppExe
    $fileVersion = [string]$exeItem.VersionInfo.FileVersion
    if (-not $fileVersion.StartsWith($AppVersion)) {
        Stop-Build "Exe FileVersion '$fileVersion' does not start with '$AppVersion'"
    }
    $productVersion = [string]$exeItem.VersionInfo.ProductVersion
    if (-not $productVersion.StartsWith($AppVersion)) {
        Stop-Build "Exe ProductVersion '$productVersion' does not start with '$AppVersion'"
    }
    Write-Host "Exe FileVersion: $fileVersion"
    Write-Host "Exe ProductVersion: $productVersion"

    $files = @(Get-ChildItem -LiteralPath $AppDir -Recurse -File)
    $fileCount = $files.Count
    $sizeBytes = ($files | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $sizeBytes) { $sizeBytes = 0 }
    $sizeMb = [math]::Round($sizeBytes / 1MB, 1)
    Write-Host "Files: $fileCount"
    Write-Host "Size: $sizeMb MB"
    # S2 is the app-only onedir: weights, sample data, docs and licenses are
    # added by S3. Measured baseline for this tree is 3290 files / 629.3 MB;
    # S3 measures 3310 files / 692.7 MB and asserts against that.
    if ($fileCount -lt 3100 -or $fileCount -gt 3500) {
        Stop-Build "File count $fileCount is outside 3100-3500 for the app-only onedir"
    }
    if ($sizeMb -lt 595 -or $sizeMb -gt 665) {
        Stop-Build "Size $sizeMb MB is outside 595-665 MB for the app-only onedir"
    }

    $forbiddenPaths = @(
        "_internal\_polars_runtime_32",
        "_internal\matplotlib",
        "_internal\PySide6\translations",
        "_internal\PySide6\Qt6Qml.dll",
        "_internal\PySide6\Qt6Quick.dll",
        "_internal\PySide6\Qt6Pdf.dll",
        "_internal\PySide6\Qt6OpenGL.dll",
        "_internal\PySide6\Qt6Network.dll",
        "_internal\PySide6\Qt6VirtualKeyboard.dll",
        "_internal\PySide6\Qt6Svg.dll",
        "_internal\torch\include",
        "_internal\torch\bin\protoc.exe"
    )
    $foundForbidden = @()
    foreach ($rel in $forbiddenPaths) {
        if (Test-Path -LiteralPath (Join-Path $AppDir $rel)) {
            $foundForbidden += $rel
        }
    }
    $badDlls = @($files | Where-Object {
        $_.Name -like "*ffmpeg*.dll" -or $_.Name -like "avcodec-*"
    })
    foreach ($bad in $badDlls) {
        $foundForbidden += $bad.FullName.Substring($AppDir.Length + 1)
    }
    if ($foundForbidden.Count -gt 0) {
        Stop-Build ("Forbidden files present: " + ($foundForbidden -join ", "))
    }

    $requiredPaths = @(
        "_internal\python312.dll",
        "_internal\torch\lib\torch_cpu.dll",
        "_internal\cv2\cv2.pyd",
        "_internal\PySide6\plugins\platforms\qwindows.dll",
        "_internal\ultralytics\cfg"
    )
    $missingRequired = @()
    foreach ($rel in $requiredPaths) {
        if (-not (Test-Path -LiteralPath (Join-Path $AppDir $rel))) {
            $missingRequired += $rel
        }
    }
    if ($missingRequired.Count -gt 0) {
        Stop-Build ("Required files missing: " + ($missingRequired -join ", "))
    }

    Write-Step "S3 staging"
    $StageDir = Join-Path $BuildDir "installer-stage"
    $StageScript = Join-Path $RepoRoot "installer\build-stage.ps1"
    if (-not (Test-Path -LiteralPath $StageScript)) {
        Stop-Build "Missing staging script: $StageScript"
    }
    $stageArgs = @{
        DistDir    = $AppDir
        OutDir     = $StageDir
        AppVersion = $AppVersion
        Tag        = "v$AppVersion"
        BuildDate  = (Get-Date).ToString("yyyy-MM-dd")
    }
    if ($KeepStage) { $stageArgs["KeepStage"] = $true }
    & $StageScript @stageArgs
    if ($LASTEXITCODE -ne 0) {
        Stop-Build "Staging assembly failed with exit code $LASTEXITCODE"
    }

    $AssertScript = Join-Path $RepoRoot "installer\assert-stage.ps1"
    if (-not (Test-Path -LiteralPath $AssertScript)) {
        Stop-Build "Missing staging assertion script: $AssertScript"
    }
    & $AssertScript -StageDir $StageDir -AppVersion $AppVersion
    if ($LASTEXITCODE -ne 0) {
        Stop-Build "Staging assertions failed with exit code $LASTEXITCODE"
    }

    Write-Step "S4/S5 installer"
    if (-not (Test-Path -LiteralPath $StageDir)) {
        Stop-Build "S3 did not produce $StageDir"
    }
    $InstallerScript = Join-Path $RepoRoot "installer\build-installer.ps1"
    if (-not (Test-Path -LiteralPath $InstallerScript)) {
        Stop-Build "Missing installer build script: $InstallerScript"
    }
    $installerArgs = @{
        AppVersion = $AppVersion
        StageDir   = $StageDir
        OutDir     = (Join-Path $DistDir "installer")
    }
    if ($Force) { $installerArgs["Force"] = $true }
    & $InstallerScript @installerArgs
    if ($LASTEXITCODE -ne 0) {
        Stop-Build "Installer build failed with exit code $LASTEXITCODE"
    }

    if (-not $KeepStage -and (Test-Path -LiteralPath $StageDir)) {
        Remove-Item -LiteralPath $StageDir -Recurse -Force
        Write-Host "Staging removed (pass -KeepStage to keep it): $StageDir"
    }

    Write-Host ""
    Write-Host "Build OK" -ForegroundColor Green
    Write-Host "Version:   $AppVersion"
    Write-Host "Onedir:    $AppDir"
    Write-Host "Exe:       $AppExe"
    Write-Host "Files:     $fileCount"
    Write-Host "Size:      $sizeMb MB"
    Write-Host "Log:       $LogFile"
} finally {
    if ($TranscriptStarted) {
        try { Stop-Transcript | Out-Null } catch { }
    }
}
