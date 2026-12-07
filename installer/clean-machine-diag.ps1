# 只读诊断：yolo-annotator 安装版「没有找到 torch」/ 自检失败（2026-12-07）
# 用法：右键“使用 PowerShell 运行”，或在 PowerShell 里执行本文件；结束后把生成的 txt 发回。
# 兼容 1.1.0 与 1.1.1：按主程序版本选择文件数/体积基线，自动从卸载注册项找安装目录。
param([string]$Root = "")
$ErrorActionPreference = 'SilentlyContinue'
$rows = New-Object System.Collections.Generic.List[string]
function Add($k, $v) { $rows.Add(('{0,-30} {1}' -f $k, $v)) }

Add '时间' (Get-Date)
$os = Get-CimInstance Win32_OperatingSystem
Add '系统' ($os.Caption + ' / ' + $os.Version + ' / ' + $os.OSArchitecture)

$defaultRoot = Join-Path $env:LOCALAPPDATA 'Programs\yolo-annotator'
$uninstall = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' |
    Where-Object { $_.DisplayName -like '*YOLO*' } |
    Sort-Object DisplayVersion -Descending |
    Select-Object -First 1
$root = $Root
if (-not $root) {
    if (Test-Path (Join-Path $defaultRoot 'yolo-annotator.exe')) { $root = $defaultRoot }
    elseif ($uninstall.InstallLocation -and (Test-Path (Join-Path $uninstall.InstallLocation 'yolo-annotator.exe'))) { $root = $uninstall.InstallLocation }
    else { $root = $defaultRoot }
}
Add '安装目录' $root
Add '用户目录' $env:USERPROFILE

$exe = Join-Path $root 'yolo-annotator.exe'
$version = '未知'
if (Test-Path $exe) {
    $item = Get-Item $exe
    $version = (([string]$item.VersionInfo.FileVersion).Trim())
    Add '主程序' ('有，' + $item.Length + ' 字节，版本 ' + $version)
} else { Add '主程序' '缺失（安装目录可能不对，见票内说明）' }
if (Test-Path (Join-Path $root 'unins000.exe')) { Add '卸载器' '有（是 setup 安装的）' } else { Add '卸载器' '缺失（可能不是 setup 安装的）' }

$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'YOLO 批量预标注工具.lnk'
if (Test-Path $lnk) {
    $sh = New-Object -ComObject WScript.Shell
    Add '桌面快捷方式指向' $sh.CreateShortcut($lnk).TargetPath
} else { Add '桌面快捷方式' '没有' }

$all = @(Get-ChildItem $root -Recurse -File -Force)
$count = $all.Count
$bytes = ($all | Measure-Object Length -Sum).Sum
$baselines = @{
    '1.1.0' = @{ Files = 3317; Bytes = 731838989 }
    '1.1.1' = @{ Files = 3313; Bytes = 731783368 }
}
$base = $baselines[$version]
if ($base) {
    Add '文件数' ('{0}（{1} 基线 {2}）' -f $count, $version, $base.Files)
    Add '总体积' ('{0}（{1} 基线 {2}）' -f $bytes, $version, $base.Bytes)
} else {
    Add '文件数' ('{0}（未知版本，无基线）' -f $count)
    Add '总体积' ('{0}（未知版本，无基线）' -f $bytes)
}

$expect = [ordered]@{
    '_internal\torch\lib\torch_cpu.dll'      = 309509120
    '_internal\torch\lib\c10.dll'            = 1135104
    '_internal\torch\lib\torch_python.dll'   = 20411392
    '_internal\torch\lib\libiomp5md.dll'     = 1633408
    '_internal\torch\_C.cp312-win_amd64.pyd'  = 9728
    '_internal\msvcp140.dll'                   = 643512
    '_internal\vcruntime140.dll'               = 178616
    '_internal\vcruntime140_1.dll'             = 50112
}
foreach ($rel in $expect.Keys) {
    $p = Join-Path $root $rel
    if (Test-Path $p) { Add $rel ((Get-Item $p).Length) } else { Add $rel '缺失' }
}

$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
Add '处理器' ($cpu.Name.Trim() + ' / ' + $cpu.NumberOfCores + ' 核 / ' + $cpu.NumberOfLogicalProcessors + ' 线程')
Add '内存(GB)' ([math]::Round($os.TotalVisibleMemorySize / 1MB, 1))

$sac = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy' -Name VerifiedAndReputablePolicyState).VerifiedAndReputablePolicyState
Add 'SAC（0关/1强制/2评估）' $sac
$mp = Get-MpComputerStatus
Add 'Defender 实时保护' $mp.RealTimeProtectionEnabled
Add 'Defender 病毒库' $mp.AntivirusSignatureVersion
$av = Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct
Add '安全软件' (($av | ForEach-Object { $_.displayName }) -join ' / ')
$det = Get-MpThreatDetection | Sort-Object InitialDetectionTime -Descending | Select-Object -First 5
if ($det) {
    Add '最近 Defender 检出' (($det | ForEach-Object { $_.InitialDetectionTime.ToString('yyyy-MM-dd HH:mm') + ' ' + ($_.Resources -join ';') }) -join ' | ')
} else { Add '最近 Defender 检出' '无或无权读取' }
$ev = Get-WinEvent -LogName 'Microsoft-Windows-Windows Defender/Operational' -MaxEvents 300 | Where-Object { $_.Id -eq 1116 -or $_.Id -eq 1117 -or $_.Id -eq 1006 -or $_.Id -eq 1015 } | Select-Object -First 5
if ($ev) {
    Add 'Defender 检测事件' (($ev | ForEach-Object { $_.TimeCreated.ToString('yyyy-MM-dd HH:mm') + ' id=' + $_.Id }) -join ' | ')
} else { Add 'Defender 检测事件' '无或无权读取' }
if ($uninstall) { Add '卸载注册项' (($uninstall.DisplayName + ' ' + $uninstall.DisplayVersion + ' @ ' + $uninstall.InstallLocation)) } else { Add '卸载注册项' '没有（可能不是 setup 安装的）' }

# 1.1.1 起会把自检结果与 traceback 落到这里；有就一起回传。
$diag = Join-Path $env:LOCALAPPDATA 'yolo-annotator'
Add '诊断目录' $diag
foreach ($name in @('selfcheck.json', 'selfcheck-result.txt', 'startup-error.log')) {
    $p = Join-Path $diag $name
    if (Test-Path $p) {
        Add ("诊断：" + $name) ('有，' + (Get-Item $p).Length + ' 字节（请一并回传）')
    } else {
        Add ("诊断：" + $name) '没有'
    }
}

$out = Join-Path $env:USERPROFILE ('yolo-diag-' + (Get-Date -Format 'yyyyMMdd-HHmm') + '.txt')
$rows | Out-File -FilePath $out -Encoding UTF8
$rows
''
'报告已写到: ' + $out
'请把这个 txt 发回；如果诊断目录里有 selfcheck.json / startup-error.log，也请一起发回。'
