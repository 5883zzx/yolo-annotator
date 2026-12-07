#requires -Version 5.1
<#
.SYNOPSIS
    A-C clean-machine acceptance runner for yolo-annotator (ticket #35).

.DESCRIPTION
    Automates the groups of docs/installer/clean-machine-acceptance.md that a
    script can honestly observe:

        A  the release artifacts (file names, SHA-256 vs the notes txt, size)
        B  install, shortcuts, app-and-features entry, package tree, data
           boundary
        C  offline start, the three weights loading from {app}, the samples
           pre-annotated and saved, cleanup, timings

    D/E/F need a second clean machine (D4 a second local account) and G belongs
    to #36; both stay manual: installer/acceptance/manual-acceptance.md.

    Use -Csv "<semicolon row>" to say what the checklist says about the
    un-scriptable facts, e.g.

        -Csv "worker=yes;offline=ok;relaunch=yes"

      worker    the repo lives in a temporary worktree on this machine (so
                "clean of the app" is checkable even though the box has Python)
      offline   the network was disabled for C1 (ok -> the run claims offline;
                anything else is recorded and C1 stays unproven)
      relaunch  the same setup was run again on an installed app (this Inno
                build then uses a "<name>.tmp" folder instead of <app>)

    Exit code is 0 only when no blocking row failed. Rows that could not run
    are reported as not-run, never as a pass.

.PARAMETER Command
    init     create or reuse this machine's state and record the setup path
    install  run B1 (and B2/B3/B4) after a successful install
    run      run A, C and the remaining checks, then write the report
    report   only rewrite the report from the recorded state

.PARAMETER Setup
    yolo-annotator-<version>-setup.exe with the install notes txt beside it.

.PARAMETER Machine
    win11 or win10. Required by init; the value is remembered afterwards.

.PARAMETER BuildRoot
    Where build.ps1 left its tree (dist\installer, or build\installer-stage).
    Used for B4's tree comparison and for C4's verify.ps1.

.PARAMETER Offline
    ok | not-set | unknown. Drives C1's honesty, see -Csv above.

.EXAMPLE
    .\installer\acceptance\accept.ps1 init -Machine win11 -Setup D:\dist\yolo-annotator-1.1.0-setup.exe

.EXAMPLE
    .\installer\acceptance\accept.ps1 run -BuildRoot build\installer-stage -Csv "worker=yes;offline=ok;relaunch=yes"
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet("init", "install", "run", "report")]
    [string]$Command = "run",
    [string]$Setup = "",
    [ValidateSet("win11", "win10")]
    [string]$Machine = "",
    [string]$BuildRoot = "",
    [ValidateSet("ok", "not-set", "unknown")]
    [string]$Offline = "not-set",
    [string]$Csv = "",
    [string]$DataDir = "",
    [string]$ResultsPath = "",
    [switch]$SkipVerify,
    [switch]$ShowWizard
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

. (Join-Path $PSScriptRoot "lib.ps1")
. (Join-Path $PSScriptRoot "common.ps1")
. (Join-Path $PSScriptRoot "drive.ps1")
. (Join-Path $PSScriptRoot "checks.ps1")
. (Join-Path $PSScriptRoot "report.ps1")

$dataDir = if ($DataDir) { Resolve-ToolPath $DataDir } else { Get-ToolDataDir }
$stateFile = Get-StatePath -DataDir $dataDir
$factsFile = Get-FactsPath -DataDir $dataDir
$workDir = Join-Path $dataDir "work"
$reportDir = Join-Path $dataDir "report"
$repoRoot = $script:RepoRoot
if (-not $ResultsPath) {
    # The ticket asks for the checklist's own result table to be filled, so that
    # is the default target; -ResultsPath is for a scratch copy.
    $ResultsPath = Join-Path (Join-Path $repoRoot "docs\installer") "clean-machine-acceptance.md"
}
$appName = Get-AppName
$appVersion = "1.1.0"
$versionSource = Join-Path $repoRoot "src\yolo_annotator\__init__.py"
if (Test-Path -LiteralPath $versionSource) {
    $initText = Get-Content -LiteralPath $versionSource -Raw
    if ($initText -match '__version__\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"') { $appVersion = $Matches[1] }
}

function Get-CsvValue {
    param([string]$Text, [string]$Key)
    if (-not $Text) { return "" }
    foreach ($part in ($Text -split ";")) {
        $eq = $part.IndexOf("=")
        if ($eq -lt 1) { continue }
        if ($part.Substring(0, $eq).Trim() -eq $Key) { return $part.Substring($eq + 1).Trim() }
    }
    return ""
}

function Get-OrCreateState {
    if (-not (Test-Path -LiteralPath $stateFile)) { return $null }
    return (Get-ToolState -Path $stateFile)
}

function Save-RowResult {
    param([string]$Id, $Result)
    Set-StateValue -Path $stateFile -Check $Id -Key "status" -Value $Result.Status
    Set-StateValue -Path $stateFile -Check $Id -Key "reason" -Value $Result.Reason
    Set-StateValue -Path $stateFile -Check $Id -Key "evidence" -Value @($Result.Evidence)
    Add-Fact -Path $factsFile -Check $Id -Key "status" -Value $Result.Status
    Add-Fact -Path $factsFile -Check $Id -Key "reason" -Value $Result.Reason
    $color = switch ($Result.Status) { "pass" { "Green" } "fail" { "Red" } default { "DarkYellow" } }
    Write-Host ("  [" + $Id + "] " + $Result.Status + " - " + $Result.Reason) -ForegroundColor $color
}

function Get-InstallProperty {
    <#
        Read a property off state.install without tripping StrictMode: an empty
        install block round-trips through JSON as an object with no properties.
    #>
    param($State, [string]$Name)
    if ($null -eq $State) { return $null }
    $block = $State.install
    if ($null -eq $block) { return $null }
    $property = $block.PSObject.Properties[$Name]
    if ($null -eq $property) { return $null }
    return $property.Value
}

function Get-InstalledDirOrEmpty {
    $state = Get-OrCreateState
    $dir = [string](Get-InstallProperty -State $state -Name "dir")
    if ($dir -and (Test-Path -LiteralPath (Join-Path $dir "yolo-annotator.exe"))) { return $dir }
    return ""
}

function Write-ReportOutputs {
    $state = Get-OrCreateState
    if ($null -eq $state) { Write-Host "No state yet; nothing to report." -ForegroundColor Yellow; return }
    New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
    $machineFile = Join-Path $reportDir ([string]$state.machine + ".md")
    $written = Write-MachineResult -State $state -Path $machineFile -AppVersion $appVersion
    Write-Host ("wrote " + $written)
    $shared = Update-ChecklistResults -State $state -Path $ResultsPath
    if ($shared.Written) {
        Write-Host ("updated " + $ResultsPath + " (" + $shared.Changed + " cells)")
    } else {
        Write-Host ("could not update checklist results: " + $shared.Reason) -ForegroundColor Yellow
    }
    $summary = Get-BlockerSummary -State $state
    Write-Host ""
    if ($summary.BlockingFailed.Count -gt 0) {
        Write-Host ("blocking rows failed: " + ($summary.BlockingFailed -join ", ")) -ForegroundColor Red
    }
    if ($summary.BlockingNotRun.Count -gt 0) {
        Write-Host ("blocking rows not run: " + ($summary.BlockingNotRun -join ", ")) -ForegroundColor DarkYellow
    }
    if (($summary.BlockingFailed.Count -eq 0) -and ($summary.BlockingNotRun.Count -eq 0)) {
        Write-Host "A-C: every blocking row passed." -ForegroundColor Green
    }
}

switch ($Command) {
    "init" {
        if (-not $Machine) { throw "init needs -Machine win11|win10" }
        $existing = Get-OrCreateState
        if ($null -ne $existing -and $existing.machine -ne $Machine) {
            throw ("State at " + $stateFile + " belongs to " + $existing.machine + "; pass -DataDir to keep machines apart.")
        }
        if ($null -eq $existing) {
            New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
            $state = New-ToolState -Machine $Machine
            Save-ToolState -Path $stateFile -State $state
            Write-Host ("created " + $stateFile + " for " + (Get-MachineLabel -Machine $Machine))
        } else {
            Write-Host ("reusing " + $stateFile + " for " + (Get-MachineLabel -Machine $Machine))
        }
        if ($Setup) {
            $setupPath = Resolve-ToolPath $Setup
            if (-not (Test-Path -LiteralPath $setupPath -PathType Leaf)) { throw ("setup not found: " + $setupPath) }
            $state = Get-OrCreateState
            $state.setupPath = $setupPath
            Save-ToolState -Path $stateFile -State $state
            Add-Fact -Path $factsFile -Check "A1" -Key "setup" -Value (Split-Path -Leaf $setupPath)
            Write-Host ("setup: " + $setupPath)
        }
    }

    "install" {
        $state = Get-OrCreateState
        if ($null -eq $state) { throw "Run init first." }
        New-Item -ItemType Directory -Force -Path $workDir | Out-Null
        Write-Host ""
        Write-Host ("==> " + (Get-RowSummary -Id "B1")) -ForegroundColor Cyan
        $installArgs = @{
            SetupPath = [string]$state.setupPath
            FactsPath = $factsFile
            WorkDir   = $workDir
            AppName   = $appName
        }
        if ($ShowWizard) { $installArgs["ShowWizard"] = $true }
        $result = Invoke-Install @installArgs
        Save-RowResult -Id "B1" -Result $result
        $state = Get-OrCreateState
        # Read the install location off the filesystem, not off the state we are
        # about to write: B1 just laid the app down and nothing recorded it yet.
        $installDir = Resolve-InstalledDir -AppDir (Get-DefaultInstallDir)
        if ($installDir) {
            $state.install = [pscustomobject]@{ dir = $installDir; at = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss") }
            Save-ToolState -Path $stateFile -State $state
            $baseline = Join-Path $workDir "install-baseline.txt"
            (Get-DirEntries -Root $installDir) | Set-Content -LiteralPath $baseline -Encoding UTF8
            Write-Host ("  [B2] " + (Get-RowSummary -Id "B2")) -ForegroundColor Cyan
            Save-RowResult -Id "B2" -Result (Invoke-ShortcutChecks -InstallDir $installDir -FactsPath $factsFile -AppName $appName)
            Write-Host ("  [B3] " + (Get-RowSummary -Id "B3")) -ForegroundColor Cyan
            Save-RowResult -Id "B3" -Result (Invoke-AppListCheck -AppName $appName -AppVersion $appVersion -FactsPath $factsFile)
            Write-Host ("  [B4] " + (Get-RowSummary -Id "B4")) -ForegroundColor Cyan
            Save-RowResult -Id "B4" -Result (Invoke-PackageTreeCheck -InstallDir $installDir -FactsPath $factsFile -BuildRoot (Resolve-ToolPath $BuildRoot) -NotesPath "" -RepoRoot $repoRoot)
        } else {
            foreach ($id in @("B2", "B3", "B4")) {
                Save-RowResult -Id $id -Result (New-CheckResult "skip" (Get-CheckTexts).NotInstalled @())
            }
        }
        Write-ReportOutputs
    }

    "run" {
        $state = Get-OrCreateState
        if ($null -eq $state) { throw "Run init first." }
        New-Item -ItemType Directory -Force -Path $workDir | Out-Null
        $worker = Get-CsvValue -Csv "worker"
        if ($worker -ne "yes") {
            foreach ($tool in @("python", "py")) {
                if (Get-Command $tool -ErrorAction SilentlyContinue) {
                    Add-StateNote -Path $stateFile -Check "B1" -Text ("clean machine not proven: " + $tool + " found (worker=" + $worker + ")")
                }
            }
        }
        Write-Host ""
        Write-Host "==> A" -ForegroundColor Cyan
        $artifact = Invoke-ArtifactChecks -SetupPath ([string]$state.setupPath) -AppVersion $appVersion -FactsPath $factsFile
        foreach ($id in @("A1", "A2", "A3")) { Save-RowResult -Id $id -Result $artifact[$id] }
        $installDir = Get-InstalledDirOrEmpty
        Write-Host ""
        Write-Host "==> C1" -ForegroundColor Cyan
        $startResult = Invoke-OfflineStartCheck -InstallDir $installDir -Offline $Offline -FactsPath $factsFile -AppName $appName
        Save-RowResult -Id "C1" -Result $startResult.Result
        Write-Host ""
        Write-Host "==> C2" -ForegroundColor Cyan
        Save-RowResult -Id "C2" -Result (Invoke-WeightsCheck -InstallDir $installDir -FactsPath $factsFile)
        Write-Host ""
        Write-Host "==> C3" -ForegroundColor Cyan
        $samples = Invoke-SamplesCheck -InstallDir $installDir -RepoRoot $repoRoot -ReportDir $reportDir
        Save-RowResult -Id "C3" -Result $samples.Result
        Write-Host ""
        Write-Host "==> C4" -ForegroundColor Cyan
        if ($SkipVerify) {
            Save-RowResult -Id "C4" -Result (New-CheckResult "skip" "verify.ps1 skipped by -SkipVerify" @())
        } else {
            $verifyLog = ""
            if ($samples -and $samples.Result -and @($samples.Result.Evidence).Count -gt 0) { $verifyLog = [string]@($samples.Result.Evidence)[0] }
            Save-RowResult -Id "C4" -Result (Invoke-CleanupCheck -InstallDir $installDir -FactsPath $factsFile -VerifyLog $verifyLog)
        }
        # B1 already timed its own install; date arithmetic across a state file
        # that spans several attempts would count yesterday's retries as
        # today's install.
        $installSeconds = 0.0
        $recorded = Get-FactValue -Path $factsFile -Check "B1" -Key "installSeconds"
        if ($null -ne $recorded -and "$recorded" -ne "") { $installSeconds = [double]$recorded }
        Write-Host ""
        Write-Host "==> C5" -ForegroundColor Cyan
        Save-RowResult -Id "C5" -Result (Get-TimingCheckResult -InstallSeconds $installSeconds -StartupSeconds ([double]$startResult.Seconds) -SampleSeconds ([double]$samples.Seconds))
        $state = Get-OrCreateState
        if ($installDir) {
            Write-Host ""
            Write-Host "==> B5" -ForegroundColor Cyan
            $baseline = Join-Path $workDir "install-baseline.txt"
            Save-RowResult -Id "B5" -Result (Invoke-DataBoundaryCheck -InstallDir $installDir -BaselinePath $baseline -FactsPath $factsFile)
        }
        Write-ReportOutputs
        $summary = Get-BlockerSummary -State (Get-OrCreateState)
        if ($summary.BlockingFailed.Count -gt 0) { exit 1 }
        exit 0
    }

    "report" {
        Write-ReportOutputs
        $state = Get-OrCreateState
        if ($null -ne $state) {
            $summary = Get-BlockerSummary -State $state
            if ($summary.BlockingFailed.Count -gt 0) { exit 1 }
        }
        exit 0
    }
}