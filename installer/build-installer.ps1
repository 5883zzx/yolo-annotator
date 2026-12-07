#requires -Version 5.1
<#
.SYNOPSIS
    Compile the Inno Setup installer from an assembled staging tree (ticket #32).

.DESCRIPTION
    Implements build.ps1 steps S4 (ISCC compile) and S5 (verify, publish, SHA-256,
    build-info.txt). Staging assembly itself is ticket #31; this script only reads
    build\installer-stage and never modifies it.

    Output: dist\installer\yolo-annotator-<version>-setup.exe and build-info.txt.
    Any failed assertion exits non-zero and leaves no partial file in dist\installer.

.PARAMETER AppVersion
    Version read from src\yolo_annotator\__init__.py by the caller.

.PARAMETER StageDir
    Staging tree that mirrors {app}. Defaults to build\installer-stage.

.PARAMETER OutDir
    Published artifact directory. Defaults to dist\installer.

.PARAMETER IsccPath
    Optional explicit ISCC.exe. Otherwise INNO_SETUP_HOME, Program Files,
    PATH and the per-user Inno Setup 7 install are searched in that order.

.PARAMETER Force
    Replace an existing dist\installer\yolo-annotator-<version>-setup.exe.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$AppVersion,
    [string]$StageDir = "build\installer-stage",
    [string]$OutDir = "dist\installer",
    [string]$IsccPath = "",
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $RepoRoot

function Resolve-FullPath {
    param([string]$Path)
    if ([System.IO.Path]::IsPathRooted($Path)) { return [System.IO.Path]::GetFullPath($Path) }
    return [System.IO.Path]::GetFullPath((Join-Path $RepoRoot $Path))
}

$script:WorkOutDir = $null
$script:PublishedSetup = $null

function Stop-Installer {
    param([string]$Message)
    Write-Host "ERROR: $Message" -ForegroundColor Red
    if ($script:PublishedSetup -and (Test-Path -LiteralPath $script:PublishedSetup)) {
        Remove-Item -LiteralPath $script:PublishedSetup -Force -ErrorAction SilentlyContinue
    }
    if ($script:WorkOutDir -and (Test-Path -LiteralPath $script:WorkOutDir)) {
        Remove-Item -LiteralPath $script:WorkOutDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    exit 1
}

$StageDir = Resolve-FullPath $StageDir
$OutDir = Resolve-FullPath $OutDir
$IssPath = Join-Path $RepoRoot "installer\yolo-annotator.iss"

if (-not (Test-Path -LiteralPath $IssPath)) { Stop-Installer "Missing installer script: $IssPath" }

# --- S4 prerequisites ---
$requiredStage = @(
    "yolo-annotator.exe", "_internal", "yolo11n.pt", "yolo11s.pt", "yolo11m.pt",
    "sample-data", "使用说明.md", "LICENSE", "SOURCE.txt",
    "licenses\THIRD-PARTY-NOTICES.txt", "licenses\AGPL-3.0.txt",
    "licenses\LGPL-3.0.txt", "licenses\GPL-3.0.txt", "licenses\Apache-2.0.txt",
    "licenses\PSF-PYTHON-3.12.txt", "licenses\MIT-yolo-annotator.txt",
    "licenses\ultralytics-LICENSE.txt", "licenses\opencv-python-LICENSE.txt",
    "licenses\opencv-python-LICENSE-3RD-PARTY.txt"
)
$missing = @($requiredStage | Where-Object { -not (Test-Path -LiteralPath (Join-Path $StageDir $_)) })
if ($missing.Count -gt 0) { Stop-Installer ("Staging is incomplete, missing: " + ($missing -join ", ")) }
if (Test-Path -LiteralPath (Join-Path $StageDir "源码")) { Stop-Installer "Staging must not contain a 源码 directory" }

$stageExe = Join-Path $StageDir "yolo-annotator.exe"
$stageExeVersion = ([string](Get-Item -LiteralPath $stageExe).VersionInfo.FileVersion).Trim()
if ($stageExeVersion -ne $AppVersion) {
    Stop-Installer "Staging exe version '$stageExeVersion' does not match AppVersion '$AppVersion'"
}

$isccCandidates = New-Object System.Collections.Generic.List[string]
if ($IsccPath) { $isccCandidates.Add($IsccPath) }
if ($env:INNO_SETUP_HOME) { $isccCandidates.Add((Join-Path $env:INNO_SETUP_HOME "ISCC.exe")) }
if ($env:ProgramFiles) { $isccCandidates.Add((Join-Path $env:ProgramFiles "Inno Setup 7\ISCC.exe")) }
$pf86 = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
if ($pf86) { $isccCandidates.Add((Join-Path $pf86 "Inno Setup 7\ISCC.exe")) }
$onPath = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($onPath) { $isccCandidates.Add($onPath.Source) }
if ($env:LOCALAPPDATA) { $isccCandidates.Add((Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 7\ISCC.exe")) }

$iscc = $null
foreach ($candidate in $isccCandidates) {
    if ($candidate -and (Test-Path -LiteralPath $candidate)) { $iscc = (Resolve-Path -LiteralPath $candidate).Path; break }
}
if (-not $iscc) {
    Stop-Installer ("ISCC.exe not found. Install Inno Setup 7.1.1 or set INNO_SETUP_HOME. " +
        "Searched: " + ($isccCandidates -join ", "))
}
$innoVersion = "unknown"
Write-Host "ISCC: $iscc"

$workOut = Join-Path $RepoRoot "build\installer-out"
$script:WorkOutDir = $workOut
if (Test-Path -LiteralPath $workOut) { Remove-Item -LiteralPath $workOut -Recurse -Force }
New-Item -ItemType Directory -Force -Path $workOut | Out-Null

$setupName = "yolo-annotator-$AppVersion-setup.exe"
Write-Host "Compiling $setupName ..."
$compileStart = Get-Date
$compileOutput = & $iscc "/DAppVersion=$AppVersion" "/DStageDir=$StageDir" "/O$workOut" $IssPath 2>&1
$compileOutput | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { Stop-Installer "ISCC failed with exit code $LASTEXITCODE" }
$compileSeconds = [math]::Round(((Get-Date) - $compileStart).TotalSeconds, 1)
$versionMatch = [regex]::Match(($compileOutput | Out-String), "Compiler engine version: Inno Setup ([0-9]+\.[0-9]+\.[0-9]+)")
if ($versionMatch.Success) { $innoVersion = $versionMatch.Groups[1].Value }
Write-Host "Inno Setup engine: $innoVersion"

$builtSetup = Join-Path $workOut $setupName
if (-not (Test-Path -LiteralPath $builtSetup)) { Stop-Installer "ISCC reported success but $builtSetup is missing" }

# --- S4 assertions ---
$setupItem = Get-Item -LiteralPath $builtSetup
$sizeMb = [math]::Round($setupItem.Length / 1MB, 1)
$sizeMbDecimal = [math]::Round($setupItem.Length / 1000000, 1)
Write-Host ("Setup size: {0} bytes ({1} MiB / {2} MB)" -f $setupItem.Length, $sizeMb, $sizeMbDecimal)
# The spec threshold is decimal MB (218.7 MB +/-10%), not MiB.
if ($sizeMbDecimal -lt 197 -or $sizeMbDecimal -gt 241) {
    Stop-Installer ("Setup size {0} MB is outside 197-241 MB" -f $sizeMbDecimal)
}
$setupVersion = (([string]$setupItem.VersionInfo.FileVersion).Trim())
if ($setupVersion -ne $AppVersion) {
    Stop-Installer "Setup FileVersion '$setupVersion' is not exactly '$AppVersion'"
}
if ($innoVersion -ne "unknown") {
    try {
        if ([version]$innoVersion -lt [version]"6.3") {
            Stop-Installer "Inno Setup $innoVersion is too old; need 6.3+ for x64compatible"
        }
    } catch {
        Stop-Installer "Could not parse Inno Setup version '$innoVersion'"
    }
}

$sha = (Get-FileHash -LiteralPath $builtSetup -Algorithm SHA256).Hash

# --- S5 publish ---
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$targetSetup = Join-Path $OutDir $setupName
if (Test-Path -LiteralPath $targetSetup) {
    if (-not $Force) { Stop-Installer "Target exists: $targetSetup. Pass -Force to replace it." }
    Remove-Item -LiteralPath $targetSetup -Force
}
Move-Item -LiteralPath $builtSetup -Destination $targetSetup -Force
$script:PublishedSetup = $targetSetup
$publishedHash = (Get-FileHash -LiteralPath $targetSetup -Algorithm SHA256).Hash
if ($publishedHash -ne $sha) { Stop-Installer "SHA-256 changed while publishing the setup" }

$stageFiles = @(Get-ChildItem -LiteralPath $StageDir -Recurse -File)
$stageSizeMb = [math]::Round((($stageFiles | Measure-Object -Property Length -Sum).Sum) / 1MB, 1)

$gitCommit = "unknown"
$gitDirty = $false
try {
    $gitCommit = ((& git rev-parse HEAD 2>$null) | Select-Object -First 1)
    if ($gitCommit) { $gitCommit = $gitCommit.Trim() }
    $gitDirty = (@(& git status --porcelain 2>$null).Count -gt 0)
} catch { }

$pythonVersion = "unknown"
$pyinstallerVersion = "unknown"
$venvPython = Join-Path $RepoRoot "build\venv\Scripts\python.exe"
if (Test-Path -LiteralPath $venvPython) {
    try { $pythonVersion = (& $venvPython -c "import sys; print(sys.version.split()[0])").Trim() } catch { }
    try { $pyinstallerVersion = (& $venvPython -m PyInstaller --version).Trim() } catch { }
} else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        try { $pythonVersion = (& $python.Source -c "import sys; print(sys.version.split()[0])").Trim() } catch { }
        try { $pyinstallerVersion = (& $python.Source -m PyInstaller --version).Trim() } catch { }
    }
}

$buildTime = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
$infoLines = @(
    "版本: $AppVersion",
    "Git commit: $gitCommit",
    "Git dirty: $gitDirty",
    "构建时间: $buildTime",
    "Python: $pythonVersion",
    "PyInstaller: $pyinstallerVersion",
    "Inno Setup: $innoVersion",
    "文件: $setupName",
    "大小: $($setupItem.Length) bytes ($sizeMb MiB / $sizeMbDecimal MB)",
    "SHA-256: $sha",
    "Staging 文件数: $($stageFiles.Count)",
    "Staging 体积: $stageSizeMb MiB",
    "ISCC 编译耗时: $compileSeconds 秒"
)
$infoPath = Join-Path $OutDir "build-info.txt"
[System.IO.File]::WriteAllText($infoPath, (($infoLines -join [Environment]::NewLine) + [Environment]::NewLine), (New-Object System.Text.UTF8Encoding($true)))

Write-Host ""
Write-Host "Installer OK" -ForegroundColor Green
Write-Host "Setup:    $targetSetup"
Write-Host "Size:     $sizeMb MiB / $sizeMbDecimal MB"
Write-Host "SHA-256:  $sha"
Write-Host "Info:     $infoPath"
exit 0
