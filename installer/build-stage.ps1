#requires -Version 5.1
<#
.SYNOPSIS
    组装安装 staging（S3，ticket #31）。

.DESCRIPTION
    把已构建的 onedir、三个权重、sample-data 文件夹、使用说明、LICENSE 组装成
    build\installer-stage，并调用 installer\build-licenses.ps1 生成 licenses\ 与
    SOURCE.txt，最后做文件数/体积/许可完整性断言。

    先在临时目录组装，全部通过后才替换 -OutDir；任一步失败都会删除临时目录，
    不会留下半成品。-KeepStage 在失败时保留临时目录便于排查。

.PARAMETER DistDir
    PyInstaller onedir，默认 dist\yolo-annotator。

.PARAMETER OutDir
    staging 输出目录，默认 build\installer-stage。

.PARAMETER WeightsDir
    三个权重所在目录，默认仓库根。

.PARAMETER SampleDataDir
    示例数据目录，默认 sample-data。

.PARAMETER DocsFile
    使用说明文件，默认 docs\使用说明.md。

.PARAMETER LicenseFile
    项目 LICENSE，默认仓库根 LICENSE。

.PARAMETER AppVersion
    版本；缺省从 src\yolo_annotator\__init__.py 解析。

.PARAMETER Tag
    源码 tag，必须显式传入且等于 v<版本>；不传即失败。

.PARAMETER BuildDate
    SOURCE.txt 里的构建日期，默认今天（YYYY-MM-DD）。

.PARAMETER KeepStage
    失败时保留临时 staging 目录，便于排查。

.EXAMPLE
    .\installer\build-stage.ps1
#>
[CmdletBinding()]
param(
    [string]$DistDir = "",
    [string]$OutDir = "",
    [string]$WeightsDir = "",
    [string]$SampleDataDir = "",
    [string]$DocsFile = "",
    [string]$LicenseFile = "",
    [string]$AppVersion = "",
    [Parameter(Mandatory = $true)][string]$Tag,
    [string]$BuildDate = "",
    [switch]$KeepStage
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

function Stop-Stage {
    param([string]$Message)
    throw $Message
}

if (-not $DistDir) { $DistDir = Join-Path $RepoRoot "dist\yolo-annotator" }
if (-not $OutDir) { $OutDir = Join-Path $RepoRoot "build\installer-stage" }
if (-not $WeightsDir) { $WeightsDir = $RepoRoot }
if (-not $SampleDataDir) { $SampleDataDir = Join-Path $RepoRoot "sample-data" }
if (-not $DocsFile) { $DocsFile = Join-Path $RepoRoot "docs\使用说明.md" }
if (-not $LicenseFile) { $LicenseFile = Join-Path $RepoRoot "LICENSE" }

$DistDir = Resolve-FullPath $DistDir
$OutDir = Resolve-FullPath $OutDir
$WeightsDir = Resolve-FullPath $WeightsDir
$SampleDataDir = Resolve-FullPath $SampleDataDir
$DocsFile = Resolve-FullPath $DocsFile
$LicenseFile = Resolve-FullPath $LicenseFile

if (-not $AppVersion) {
    $initPath = Join-Path $RepoRoot "src\yolo_annotator\__init__.py"
    if (-not (Test-Path -LiteralPath $initPath)) { Stop-Stage "Missing version source: $initPath" }
    $initText = Get-Content -LiteralPath $initPath -Raw
    if ($initText -notmatch '__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"') {
        Stop-Stage "Could not parse __version__ from $initPath"
    }
    $AppVersion = $Matches[1]
}
if ($Tag -ne "v$AppVersion") {
    Stop-Stage "Source tag must be v$AppVersion, got $Tag"
}
if (-not $BuildDate) { $BuildDate = (Get-Date).ToString("yyyy-MM-dd") }

$Weights = @("yolo11n.pt", "yolo11s.pt", "yolo11m.pt")
$SampleFiles = @("01-街景.jpg", "02-街景.jpg", "03-空白.png", "README.txt")

# --- preflight: 一次性列全缺失输入 ---
$missing = @()
$LicensesScript = Join-Path $PSScriptRoot "build-licenses.ps1"
$requiredInputs = @(
    @{ Path = $DistDir; Kind = "Container"; Label = "onedir" },
    @{ Path = (Join-Path $DistDir "yolo-annotator.exe"); Kind = "Leaf"; Label = "onedir exe" },
    @{ Path = (Join-Path $DistDir "_internal"); Kind = "Container"; Label = "onedir _internal" },
    @{ Path = $LicensesScript; Kind = "Leaf"; Label = "license generator" },
    @{ Path = $SampleDataDir; Kind = "Container"; Label = "sample-data" },
    @{ Path = $DocsFile; Kind = "Leaf"; Label = "使用说明" },
    @{ Path = $LicenseFile; Kind = "Leaf"; Label = "LICENSE" }
)
foreach ($weight in $Weights) {
    $requiredInputs += @{ Path = (Join-Path $WeightsDir $weight); Kind = "Leaf"; Label = $weight }
}
foreach ($sample in $SampleFiles) {
    $requiredInputs += @{ Path = (Join-Path $SampleDataDir $sample); Kind = "Leaf"; Label = "sample-data\$sample" }
}
foreach ($item in $requiredInputs) {
    $exists = if ($item.Kind -eq "Container") { Test-Path -LiteralPath $item.Path -PathType Container } else { Test-Path -LiteralPath $item.Path -PathType Leaf }
    if (-not $exists) { $missing += "$($item.Label) ($($item.Path))" }
}
if ($missing.Count -gt 0) {
    $hint = ""
    if (@($missing | Where-Object { $_ -match 'yolo11[nms]\.pt' }).Count -gt 0) {
        $hint = " (weights: run .\download_weights.ps1)"
    }
    Stop-Stage ("Missing staging inputs: " + ($missing -join "; ") + $hint)
}

$Parent = Split-Path -Parent $OutDir
New-Item -ItemType Directory -Force -Path $Parent | Out-Null
$TempStage = Join-Path $Parent (".installer-stage.tmp-" + $PID)
if (Test-Path -LiteralPath $TempStage) {
    Remove-Item -LiteralPath $TempStage -Recurse -Force
}

try {
    Write-Host "Staging: $OutDir"
    Write-Host "Version: $AppVersion"
    New-Item -ItemType Directory -Force -Path $TempStage | Out-Null

    Write-Host "Copying onedir ..."
    Copy-Item -Path (Join-Path $DistDir "*") -Destination $TempStage -Recurse -Force
    foreach ($weight in $Weights) {
        Copy-Item -LiteralPath (Join-Path $WeightsDir $weight) -Destination $TempStage -Force
    }
    Write-Host "Copying sample-data / docs / LICENSE ..."
    Copy-Item -LiteralPath $SampleDataDir -Destination (Join-Path $TempStage "sample-data") -Recurse -Force
    Copy-Item -LiteralPath $DocsFile -Destination (Join-Path $TempStage "使用说明.md") -Force
    Copy-Item -LiteralPath $LicenseFile -Destination (Join-Path $TempStage "LICENSE") -Force

    Write-Host "Generating licenses and SOURCE.txt ..."
    & $LicensesScript -Tree $DistDir -Out $TempStage -Version $AppVersion -Tag $Tag -BuildDate $BuildDate
    if ($LASTEXITCODE -ne 0) {
        Stop-Stage "License generation/self-check failed with exit code $LASTEXITCODE"
    }

    # --- assertions ---
    $stageLicenseHash = (Get-FileHash -LiteralPath (Join-Path $TempStage "LICENSE") -Algorithm SHA256).Hash
    $mitHash = (Get-FileHash -LiteralPath (Join-Path $TempStage "licenses\MIT-yolo-annotator.txt") -Algorithm SHA256).Hash
    if ($stageLicenseHash -ne $mitHash) {
        Stop-Stage "licenses\MIT-yolo-annotator.txt must equal the staging LICENSE"
    }

    $requiredStage = @(
        "yolo-annotator.exe", "_internal", "yolo11n.pt", "yolo11s.pt", "yolo11m.pt",
        "sample-data", "使用说明.md", "LICENSE", "SOURCE.txt",
        "licenses\THIRD-PARTY-NOTICES.txt", "licenses\AGPL-3.0.txt",
        "licenses\LGPL-3.0.txt", "licenses\GPL-3.0.txt", "licenses\Apache-2.0.txt",
        "licenses\PSF-PYTHON-3.12.txt", "licenses\MIT-yolo-annotator.txt",
        "licenses\ultralytics-LICENSE.txt", "licenses\opencv-python-LICENSE.txt",
        "licenses\opencv-python-LICENSE-3RD-PARTY.txt"
    )
    $missingStage = @($requiredStage | Where-Object { -not (Test-Path -LiteralPath (Join-Path $TempStage $_)) })
    if ($missingStage.Count -gt 0) {
        Stop-Stage ("Staging is incomplete, missing: " + ($missingStage -join ", "))
    }
    if (Test-Path -LiteralPath (Join-Path $TempStage "源码")) {
        Stop-Stage "Staging must not contain a 源码 directory"
    }

    $stageFiles = @(Get-ChildItem -LiteralPath $TempStage -Recurse -File)
    $stageFileCount = $stageFiles.Count
    $stageSizeBytes = ($stageFiles | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $stageSizeBytes) { $stageSizeBytes = 0 }
    $stageSizeMb = [math]::Round($stageSizeBytes / 1MB, 1)
    Write-Host "Files: $stageFileCount"
    Write-Host "Size:  $stageSizeMb MB"

    # --- publish ---
    if (Test-Path -LiteralPath $OutDir) {
        Remove-Item -LiteralPath $OutDir -Recurse -Force
    }
    Move-Item -LiteralPath $TempStage -Destination $OutDir

    Write-Host ""
    Write-Host "Staging OK" -ForegroundColor Green
    Write-Host "Staging: $OutDir"
    Write-Host "Files:   $stageFileCount"
    Write-Host "Size:    $stageSizeMb MB"
    Write-Host "Licenses: $OutDir\licenses"
    Write-Host "Source:  $OutDir\SOURCE.txt"
} catch {
    if (-not $KeepStage -and (Test-Path -LiteralPath $TempStage)) {
        Remove-Item -LiteralPath $TempStage -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($KeepStage -and (Test-Path -LiteralPath $TempStage)) {
        Write-Host "Kept failed staging for inspection: $TempStage" -ForegroundColor Yellow
    }
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
exit 0
