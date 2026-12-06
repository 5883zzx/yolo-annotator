<#
.SYNOPSIS
    补齐 yolo-annotator 的模型权重。

.DESCRIPTION
    把 yolo11*.pt 下载到脚本所在目录（即项目根目录）。放到这里之后，界面「模型」
    下拉里选中的名字会直接命中本地文件，不再触发 ultralytics 的联网下载。

    为什么要用这个脚本而不是让 ultralytics 自己下：在证书链不全、走公司代理或
    安全软件做 TLS 中间人的机器上，它的下载会报 SSL_CERTIFICATE_VERIFY_FAILED。
    这里用 curl.exe --ssl-no-revoke 绕开证书吊销检查，下载完再校验文件是不是
    完整的权重（.pt 本质上是 zip 包），被代理劫持成 HTML 页面的假文件会被丢掉。

    已存在且校验通过的文件默认跳过，不会重复下 40MB。

.PARAMETER Models
    要补的权重名。默认界面下拉里的三个：yolo11n.pt / yolo11s.pt / yolo11m.pt。
    也可以写别的官方名字，如 yolo11l.pt。

.PARAMETER Dest
    下载到哪个目录，默认脚本所在目录（也就是项目根目录）。

.PARAMETER BaseUrl
    权重来源，默认 ultralytics 的 v8.4.0 Release。国内网络慢可以换成镜像，
    文件名会直接拼在这个地址后面。

.PARAMETER Force
    本地已有也重新下载。

.EXAMPLE
    .\download_weights.ps1

.EXAMPLE
    .\download_weights.ps1 -Models yolo11n.pt,yolo11m.pt

.EXAMPLE
    .\download_weights.ps1 -Models yolo11m.pt -Force
#>
[CmdletBinding()]
param(
    [string[]]$Models = @('yolo11n.pt', 'yolo11s.pt', 'yolo11m.pt'),
    [string]$Dest = '',
    [string]$BaseUrl = 'https://github.com/ultralytics/assets/releases/download/v8.4.0',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'

function Test-WeightFile {
    <# 权重是不是完整的：至少 1MB，且开头是 zip（PK\x03\x04）或旧式 pickle（\x80）。 #>
    param([string]$Path)

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    if ((Get-Item -LiteralPath $Path).Length -lt 1MB) { return $false }

    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $head = New-Object byte[] 4
        $read = $stream.Read($head, 0, 4)
        if ($read -lt 2) { return $false }
        if ($head[0] -eq 0x50 -and $head[1] -eq 0x4B) { return $true }   # zip
        if ($head[0] -eq 0x80) { return $true }                          # torch pickle
        return $false
    } finally {
        $stream.Dispose()
    }
}

function Invoke-Download {
    param([string]$Url, [string]$OutFile)

    $part = "$OutFile.part"
    Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue

    if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
        # --ssl-no-revoke：这台机器上证书吊销检查会直接失败；-L 跟随 Release 的跳转。
        & curl.exe --ssl-no-revoke -L --fail --silent --show-error -o $part $Url
        if ($LASTEXITCODE -ne 0) {
            Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
            throw "curl 下载失败（退出码 $LASTEXITCODE）"
        }
    } else {
        try {
            Invoke-WebRequest -Uri $Url -OutFile $part -UseBasicParsing
        } catch {
            Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
            throw "下载失败：$($_.Exception.Message)"
        }
    }

    Move-Item -LiteralPath $part -Destination $OutFile -Force
}

# PowerShell 5.1 在参数默认值里拿不到 $PSScriptRoot，所以在这里补默认值。
if (-not $Dest) { $Dest = $PSScriptRoot }

if (-not (Test-Path -LiteralPath $Dest -PathType Container)) {
    throw "目标目录不存在：$Dest"
}
$Dest = (Resolve-Path -LiteralPath $Dest).Path
$BaseUrl = $BaseUrl.TrimEnd('/')

Write-Host "目标目录：$Dest"
Write-Host ""

$failed = @()
$downloaded = 0
$skipped = 0

foreach ($name in $Models) {
    $name = $name.Trim()
    if (-not $name) { continue }

    $target = Join-Path $Dest $name

    if (-not $Force -and (Test-WeightFile -Path $target)) {
        $mb = (Get-Item -LiteralPath $target).Length / 1MB
        Write-Host ("  [跳过] {0} 已存在（{1:N1} MB）" -f $name, $mb)
        $skipped++
        continue
    }

    $url = "$BaseUrl/$name"
    Write-Host ("  [下载] {0}  <- {1}" -f $name, $url)

    try {
        Invoke-Download -Url $url -OutFile $target
        if (-not (Test-WeightFile -Path $target)) {
            Remove-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
            throw "文件校验不通过：不是完整的权重（可能被代理替换成了 HTML 页面）"
        }
        $mb = (Get-Item -LiteralPath $target).Length / 1MB
        Write-Host ("  [完成] {0}  {1:N1} MB" -f $name, $mb)
        $downloaded++
    } catch {
        Remove-Item -LiteralPath "$target.part" -Force -ErrorAction SilentlyContinue
        Write-Warning ("  [失败] {0}：{1}" -f $name, $_.Exception.Message)
        $failed += $name
    }
}

Write-Host ""
Write-Host ("完成：新下载 {0} 个，跳过 {1} 个，失败 {2} 个" -f $downloaded, $skipped, $failed.Count)

if ($failed.Count -gt 0) {
    Write-Host ("没下成的：{0}" -f ($failed -join ', '))
    Write-Host "可以重试本脚本；也可以手动下载后放进上面的目标目录，界面上点「浏览…」也能直接选任意 .pt。"
    exit 1
}

Write-Host "现在回界面，模型下拉里的名字会直接读本地文件，不会再联网。"
exit 0
