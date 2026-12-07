<#
.SYNOPSIS
    生成安装包的 licenses/ 与 SOURCE.txt，并做许可自检（#30）。

.DESCRIPTION
    以最终打包树（PyInstaller onedir 或 staging）为输入：
      - 扫每个 *.dist-info/METADATA 生成 THIRD-PARTY-NOTICES.txt（UTF-8 BOM）；
      - 复制 AGPL/LGPL/GPL/Apache/PSF/MIT 全文与 ultralytics/OpenCV 上游原文；
      - 生成 SOURCE.txt（固定 tag、仓库地址、构建日期、权重来源、失效兜底）；
      - 自检组件行、Qt 白名单、FFmpeg、版本与源码 tag；任一不满足退出码非零。

    真正的生成逻辑在 installer/build_licenses.py；本脚本只负责找 Python 并转发参数。

.EXAMPLE
    .\installer\build-licenses.ps1 -Tree dist\yolo-annotator -Out build\licenses-check -Tag v1.1.0 -BuildDate 2026-12-07
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Tree,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Version = "",
    [Parameter(Mandatory = $true)][string]$Tag,
    [string]$Commit = "",
    [string]$BuildDate = "",
    [string]$RepoUrl = "https://github.com/5883zzx/yolo-annotator"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $RepoRoot
$Script = Join-Path $RepoRoot "installer\build_licenses.py"

if (-not (Test-Path -LiteralPath $Script -PathType Leaf)) {
    Write-Error "Missing license generator: $Script"
    exit 1
}

$VenvPython = Join-Path $RepoRoot "build\venv\Scripts\python.exe"
if (Test-Path -LiteralPath $VenvPython -PathType Leaf) {
    $Python = $VenvPython
    $PythonArgs = @()
} else {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        $Python = $py.Source
        $PythonArgs = @("-3.12")
    } else {
        $Python = (Get-Command python -ErrorAction SilentlyContinue).Source
        $PythonArgs = @()
    }
}
if (-not $Python) {
    Write-Error "Could not find Python 3.12 (build\venv, py -3.12, or python)"
    exit 1
}

$arguments = @($Script, "--tree", $Tree, "--out", $Out, "--repo-url", $RepoUrl)
if ($Version) { $arguments += @("--version", $Version) }
$arguments += @("--tag", $Tag)
if ($Commit) { $arguments += @("--commit", $Commit) }
if ($BuildDate) { $arguments += @("--build-date", $BuildDate) }

& $Python @PythonArgs @arguments
if ($LASTEXITCODE -ne 0) {
    Write-Error "License generation/self-check failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}
