#requires -Version 5.1
<#
.SYNOPSIS
    S3 staging 静态断言：文件数、体积与 exe 版本（ticket #31）。

.DESCRIPTION
    只读取已组装好的 staging，不做复制。阈值按 1.1.0 裁剪后实测基线：
    3310 文件 / 692.7 MB，允许 ±5%（3145–3475 文件、658–728 MB）。
    #25/#28 的 3907 文件是 #29 裁剪前的盘点值，不能用于最终树。

.PARAMETER StageDir
    staging 目录，默认 build\installer-stage。

.PARAMETER AppVersion
    期望版本；缺省从 src\yolo_annotator\__init__.py 解析。
#>
[CmdletBinding()]
param(
    [string]$StageDir = "",
    [string]$AppVersion = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $RepoRoot

function Stop-Assert {
    param([string]$Message)
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

if (-not $StageDir) { $StageDir = Join-Path $RepoRoot "build\installer-stage" }
if (-not [System.IO.Path]::IsPathRooted($StageDir)) { $StageDir = Join-Path $RepoRoot $StageDir }
$StageDir = [System.IO.Path]::GetFullPath($StageDir)

if (-not (Test-Path -LiteralPath $StageDir -PathType Container)) {
    Stop-Assert "Staging directory not found: $StageDir"
}

if (-not $AppVersion) {
    $initPath = Join-Path $RepoRoot "src\yolo_annotator\__init__.py"
    if (-not (Test-Path -LiteralPath $initPath)) { Stop-Assert "Missing version source: $initPath" }
    $initText = Get-Content -LiteralPath $initPath -Raw
    if ($initText -notmatch '__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"') {
        Stop-Assert "Could not parse __version__ from $initPath"
    }
    $AppVersion = $Matches[1]
}

$stageExe = Join-Path $StageDir "yolo-annotator.exe"
if (-not (Test-Path -LiteralPath $stageExe -PathType Leaf)) {
    Stop-Assert "Missing staging exe: $stageExe"
}
$stageExeVersion = [string](Get-Item -LiteralPath $stageExe).VersionInfo.FileVersion
if (-not $stageExeVersion.StartsWith($AppVersion)) {
    Stop-Assert "Staging exe version '$stageExeVersion' does not match $AppVersion"
}
if (Test-Path -LiteralPath (Join-Path $StageDir "源码")) {
    Stop-Assert "Staging must not contain a 源码 directory"
}

$files = @(Get-ChildItem -LiteralPath $StageDir -Recurse -File)
$fileCount = $files.Count
$sizeBytes = ($files | Measure-Object -Property Length -Sum).Sum
if ($null -eq $sizeBytes) { $sizeBytes = 0 }
$sizeMb = [math]::Round($sizeBytes / 1MB, 1)

Write-Host "Files: $fileCount"
Write-Host "Size:  $sizeMb MB"
if ($fileCount -lt 3145 -or $fileCount -gt 3475) {
    Stop-Assert "Staging file count $fileCount is outside 3145-3475"
}
if ($sizeMb -lt 658 -or $sizeMb -gt 728) {
    Stop-Assert "Staging size $sizeMb MB is outside 658-728 MB"
}

Write-Host "Staging assertions OK" -ForegroundColor Green
Write-Host "Staging: $StageDir"
exit 0
