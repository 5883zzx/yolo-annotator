#requires -Version 5.1
<#
.SYNOPSIS
    End-to-end smoke test for the real yolo-annotator exe.

.DESCRIPTION
    Runs the real frozen exe on the three sample-data images and asserts the
    four release-gate checks from the build script spec (#33):

      1. all three sample images finish pre-annotation with 0 failures;
      2. at least 5 boxes total; after saving, labels\01-<name>.txt exists and
         its line count equals the number of pre-annotated boxes for that
         image (not a hard-coded 5);
      3. after closing there is no leftover yolo-annotator process and no new
         %TEMP%\_MEI* directory;
      4. the automation path is committed to the repo: the exe is driven by
         its offscreen Qt --smoke entry (src\yolo_annotator\smoke.py) instead
         of pixel-level UI automation.

    The exe writes a smoke-result.json; this script cross-checks it against
    the draft file and the label files on disk, so the assertions do not rely
    on the driver's own summary alone.

    Run this before every release. It is NOT part of build.ps1.

.PARAMETER Exe
    Explicit exe path. Takes precedence over -SkipInstall / staging.

.PARAMETER SkipInstall
    Use the installed exe instead of build\installer-stage\yolo-annotator.exe.
    The default install location is
    %LOCALAPPDATA%\Programs\yolo-annotator\yolo-annotator.exe; override it
    with -InstalledExe.

.PARAMETER InstalledExe
    Installed exe path used with -SkipInstall.

.PARAMETER TimeoutSeconds
    Model load + pre-annotation budget in seconds (default 600).

.PARAMETER Model
    Optional weight name/path; defaults to the app default (yolo11s.pt).

.PARAMETER KeepTemp
    Keep the build\verify-<timestamp> working directory (labels, draft,
    smoke-result.json) even when everything passes.

.EXAMPLE
    .\verify.ps1

.EXAMPLE
    .\verify.ps1 -SkipInstall

.EXAMPLE
    .\verify.ps1 -Exe 'D:\apps\yolo-annotator\yolo-annotator.exe' -Model yolo11n.pt
#>
[CmdletBinding()]
param(
    [string]$Exe = "",
    [switch]$SkipInstall,
    [string]$InstalledExe = "",
    [int]$TimeoutSeconds = 600,
    [string]$Model = "",
    [switch]$KeepTemp
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $RepoRoot

$script:failures = New-Object System.Collections.Generic.List[string]

function Write-Step {
    param([string]$Name)
    Write-Host ""
    Write-Host "==> $Name" -ForegroundColor Cyan
}

function Add-Pass {
    param([string]$Message)
    Write-Host "  PASS $Message" -ForegroundColor Green
}

function Add-Failure {
    param([string]$Message)
    $script:failures.Add($Message) | Out-Null
    Write-Host "  FAIL $Message" -ForegroundColor Red
}

function Fail-Now {
    param([string]$Message)
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

function Resolve-TargetExe {
    if ($Exe) {
        if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) {
            Fail-Now "Exe not found: $Exe"
        }
        return (Resolve-Path -LiteralPath $Exe).Path
    }

    if ($SkipInstall) {
        $candidates = @()
        if ($InstalledExe) {
            $candidates += $InstalledExe
        } else {
            $localApp = [Environment]::GetFolderPath("LocalApplicationData")
            if ($localApp) {
                $candidates += (Join-Path $localApp "Programs\yolo-annotator\yolo-annotator.exe")
            }
            if ($env:LOCALAPPDATA) {
                $candidates += (Join-Path $env:LOCALAPPDATA "Programs\yolo-annotator\yolo-annotator.exe")
            }
        }
        foreach ($candidate in $candidates) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                return (Resolve-Path -LiteralPath $candidate).Path
            }
        }
        Fail-Now ("Installed exe not found. Expected " + ($candidates -join " or ") + "; pass -InstalledExe or run -SkipInstall off.")
    }

    $stagingExe = Join-Path $RepoRoot "build\installer-stage\yolo-annotator.exe"
    if (-not (Test-Path -LiteralPath $stagingExe -PathType Leaf)) {
        Fail-Now "Staging exe not found: $stagingExe. Run .\build.ps1 -KeepStage first (or pass -SkipInstall / -Exe)."
    }
    return (Resolve-Path -LiteralPath $stagingExe).Path
}

$targetExe = Resolve-TargetExe
$sampleDir = Join-Path $RepoRoot "sample-data"
if (-not (Test-Path -LiteralPath $sampleDir -PathType Container)) {
    Fail-Now "sample-data not found: $sampleDir"
}
$sampleImages = @(Get-ChildItem -LiteralPath $sampleDir -File | Where-Object {
    $_.Extension -in @(".jpg", ".jpeg", ".png")
})
if ($sampleImages.Count -ne 3) {
    Fail-Now "sample-data must contain exactly 3 images, found $($sampleImages.Count)"
}

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$workDir = Join-Path $RepoRoot ("build\verify-{0}" -f $stamp)
$imagesDir = Join-Path $workDir "images"
$resultPath = Join-Path $workDir "smoke-result.json"
New-Item -ItemType Directory -Force -Path $imagesDir | Out-Null
# Copy the images only; labels/.annotator from an earlier manual run must not
# make this look like a re-open instead of a fresh pre-annotation.
foreach ($image in $sampleImages) {
    Copy-Item -LiteralPath $image.FullName -Destination $imagesDir -Force
}

$tempRoot = [System.IO.Path]::GetTempPath()
# Only new processes / _MEI directories are attributed to this run: an unrelated
# app that is already running, or another PyInstaller one-file app's temp dir,
# must not fail the release gate. Pre-existing leftovers are reported below.
$procBaseline = @(Get-Process -Name "yolo-annotator" -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$meiBaseline = @(Get-ChildItem -LiteralPath $tempRoot -Directory -Filter "_MEI*" -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
if ($procBaseline.Count -gt 0) {
    Write-Warning ("Pre-existing yolo-annotator process(es) before this run: " + ($procBaseline -join ", "))
}
if ($meiBaseline.Count -gt 0) {
    Write-Warning ("Pre-existing %TEMP%_MEI* director(ies) before this run: " + (($meiBaseline | ForEach-Object { Split-Path -Leaf $_ }) -join ", "))
}

Write-Step "Run real exe"
Write-Host "Exe:      $targetExe"
Write-Host "Images:   $imagesDir"
Write-Host "Result:   $resultPath"
Write-Host "Timeout:  $TimeoutSeconds s"

$argument = '--smoke "{0}" "{1}"' -f $imagesDir, $resultPath
if ($Model) {
    $argument += ' --model "{0}"' -f $Model
}
$argument += ' --timeout-seconds {0}' -f $TimeoutSeconds

$launched = Start-Process -FilePath $targetExe -ArgumentList $argument -WorkingDirectory $workDir -PassThru
$waitSeconds = $TimeoutSeconds + 30
$deadline = (Get-Date).AddSeconds($waitSeconds)
while (-not $launched.HasExited -and (Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 250
}
$timedOut = -not $launched.HasExited
if ($timedOut) {
    try {
        $launched.Kill()
        $null = $launched.WaitForExit(5000)
    } catch {
        # Already gone between the check and Kill.
    }
}
$exitCode = -1
if ($launched.HasExited) {
    $exitCode = $launched.ExitCode
}
Write-Host "Exit code: $exitCode (timed out: $timedOut)"

Write-Step "Exit cleanup"
$graceDeadline = (Get-Date).AddSeconds(10)
$newProcesses = @()
do {
    $newProcesses = @(Get-Process -Name "yolo-annotator" -ErrorAction SilentlyContinue | Where-Object {
        $procBaseline -notcontains $_.Id
    })
    if ($newProcesses.Count -eq 0) { break }
    Start-Sleep -Milliseconds 250
} while ((Get-Date) -lt $graceDeadline)
if ($newProcesses.Count -gt 0) {
    Add-Failure ("leftover yolo-annotator process(es): " + (($newProcesses | ForEach-Object { "$($_.Id)" }) -join ", "))
} else {
    Add-Pass "no leftover yolo-annotator process"
}

$newMei = @(Get-ChildItem -LiteralPath $tempRoot -Directory -Filter "_MEI*" -ErrorAction SilentlyContinue | Where-Object {
    $meiBaseline -notcontains $_.FullName
})
if ($newMei.Count -gt 0) {
    Add-Failure ("leftover %TEMP%\_MEI* director(ies): " + (($newMei | ForEach-Object { $_.Name }) -join ", "))
} else {
    Add-Pass "no new %TEMP%\_MEI* directory"
}

Write-Step "Assertions"
if ($timedOut) {
    Add-Failure "exe did not exit within $waitSeconds seconds"
}
if ($exitCode -ne 0) {
    Add-Failure "exe exited with code $exitCode"
}

$result = $null
if (-not (Test-Path -LiteralPath $resultPath -PathType Leaf)) {
    Add-Failure "smoke result missing: $resultPath"
} else {
    try {
        $result = Get-Content -LiteralPath $resultPath -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        Add-Failure "smoke result is not valid JSON: $($_.Exception.Message)"
    }
}

if ($null -ne $result) {
    if ($result.fatal) {
        Add-Failure "smoke driver failed: $($result.fatal)"
    } elseif (($result.PSObject.Properties.Name -notcontains "batch") -or ($result.batch.PSObject.Properties.Name -notcontains "total")) {
        Add-Failure "smoke result has no batch summary"
    } else {
        if (-not $result.frozen) {
            Add-Failure "smoke ran from source, not a frozen exe: $($result.exe)"
        }
        if ($result.qtPlatform -ne "offscreen") {
            Add-Failure "expected offscreen Qt, got '$($result.qtPlatform)'"
        }
        if (@($result.images).Count -ne 3) {
            Add-Failure "expected 3 image rows, got $(@($result.images).Count)"
        }
        if ($result.batch.total -ne 3) {
            Add-Failure "batch total is $($result.batch.total), expected 3"
        }
        if ($result.batch.failed -ne 0) {
            Add-Failure "batch failures: $($result.batch.failed) ($(@($result.batch.errors) -join '; '))"
        } else {
            Add-Pass "0 pre-annotation failures"
        }
        if ($result.batch.done -ne 3) {
            Add-Failure "pre-annotated $($result.batch.done)/3 images"
        } else {
            Add-Pass "3/3 sample images pre-annotated"
        }
        if ($result.batch.skipped -ne 0) {
            Add-Failure "batch skipped $($result.batch.skipped) image(s); fresh work dir must not skip"
        }
        if ($result.batch.crashed) {
            Add-Failure "batch crashed: $($result.batch.crashed)"
        }
        foreach ($row in @($result.images)) {
            if (-not $row.saved) {
                Add-Failure "not saved: $($row.name) ($($row.error))"
            }
            if ($null -eq $row.boxes) {
                Add-Failure "no pre-annotation result: $($row.name)"
            } elseif ($row.txtLines -ne $row.boxes) {
                Add-Failure "$($row.name): txt lines $($row.txtLines) != pre-annotated boxes $($row.boxes)"
            }
        }
    }
}

# Independent evidence on disk: drafts.json is the source of truth for the
# pre-annotated box count, labels/*.txt is the deliverable.
$draftPath = Join-Path $imagesDir ".annotator\drafts.json"
$labelsDir = Join-Path $imagesDir "labels"
$totalBoxes = 0
$found01 = $false
if (-not (Test-Path -LiteralPath $draftPath -PathType Leaf)) {
    Add-Failure "draft missing: $draftPath"
} else {
    try {
        $draft = Get-Content -LiteralPath $draftPath -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        Add-Failure "draft is not valid JSON: $($_.Exception.Message)"
        $draft = $null
    }
    if ($null -ne $draft) {
        $entries = @($draft.images.PSObject.Properties)
        $imageNames = @($sampleImages | ForEach-Object { $_.Name })
        if ($entries.Count -ne $imageNames.Count) {
            Add-Failure "draft has $($entries.Count) entries, expected $($imageNames.Count)"
        }
        foreach ($name in $imageNames) {
            $property = $entries | Where-Object { $_.Name -eq $name } | Select-Object -First 1
            if ($null -eq $property) {
                Add-Failure "draft missing entry: $name"
                continue
            }
            $entry = $property.Value
            if (-not $entry.model) {
                Add-Failure "$name has no model record (not pre-annotated)"
            }
            $expected = @($entry.boxes).Count
            $totalBoxes += $expected

            $labelPath = Join-Path $labelsDir ([System.IO.Path]::GetFileNameWithoutExtension($name) + ".txt")
            if (-not (Test-Path -LiteralPath $labelPath -PathType Leaf)) {
                Add-Failure "label missing: $labelPath"
                continue
            }
            $lines = @(Get-Content -LiteralPath $labelPath -Encoding UTF8 | Where-Object { $_.Trim() -ne "" }).Count
            if ($lines -ne $expected) {
                Add-Failure ($name + ": label lines " + $lines + " != pre-annotated boxes " + $expected)
            }
            if ($name -like "01-*") {
                $found01 = $true
                if ($expected -lt 5) {
                    Add-Failure "01 image has only $expected box(es); expected at least 5"
                } else {
                    Add-Pass "01 image has $expected boxes (>= 5)"
                }
                Add-Pass "01 label exists with $lines line(s) = $expected pre-annotated box(es)"
            }
        }
        if (-not $found01) {
            Add-Failure "no 01-* sample image found in draft"
        }
        if ($totalBoxes -lt 5) {
            Add-Failure "only $totalBoxes box(es) across 3 images; expected at least 5"
        } else {
            Add-Pass "$totalBoxes boxes across 3 images (>= 5)"
        }
    }
}

Write-Step "Result"
if ($script:failures.Count -gt 0) {
    Write-Host ""
    Write-Host ("verify FAILED: {0} assertion(s)" -f $script:failures.Count) -ForegroundColor Red
    foreach ($failure in $script:failures) {
        Write-Host "  - $failure" -ForegroundColor Red
    }
    Write-Host "Work dir kept for inspection: $workDir"
    exit 1
}

Write-Host ""
Write-Host "verify PASS" -ForegroundColor Green
Write-Host "Exe:    $targetExe"
Write-Host "Boxes:  $totalBoxes"
Write-Host "Result: $resultPath"
if ($KeepTemp) {
    Write-Host "Work dir kept: $workDir"
} else {
    Remove-Item -LiteralPath $workDir -Recurse -Force -ErrorAction SilentlyContinue
}
exit 0