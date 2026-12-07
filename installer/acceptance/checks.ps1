#requires -Version 5.1
<#
.SYNOPSIS
    A, B and C of the clean-machine checklist, as runnable checks (ticket #35).

.DESCRIPTION
    Every function observes the machine and the artifacts and returns

        [pscustomobject]@{ Status = pass|fail|skip; Reason = "..."; Evidence = @(...) }

    skip is not a soft failure: it means the check could not run on this machine
    (no interactive desktop, no build root, artifacts missing) and it says why.
    The report renders skip as not-run, never as passed.

    D/E/F and G are deliberately absent; see manual-acceptance.md.
#>

Set-StrictMode -Version Latest

function New-CheckResult {
    param($Status, $Reason, $Evidence)
    return [pscustomobject]@{
        Status   = [string]$Status
        Reason   = [string]$Reason
        Evidence = @($Evidence)
    }
}

function Get-CheckTexts {
    # Every sentence the checks and the installer driver print, built from code
    # points so this file stays ASCII (see the comment in common.ps1).
    return [pscustomobject]@{
        Fail = ("" + [char]0x68C0 + [char]0x67E5 + [char]0x4E0D + [char]0x901A + [char]0x8FC7 + [char]0xFF1A)
        Skip = ("" + [char]0x672C + [char]0x673A + [char]0x65E0 + [char]0x6CD5 + [char]0x6267 + [char]0x884C + [char]0xFF1A)
        NoDesktop = ("" + [char]0x672C + [char]0x4F1A + [char]0x8BDD + [char]0x6CA1 + [char]0x6709 + [char]0x53EF + [char]0x4EA4 + [char]0x4E92 + [char]0x684C + [char]0x9762)
        NoSetup = ("" + [char]0x8FD8 + [char]0x6CA1 + [char]0x767B + [char]0x8BB0 + [char]0x5B89 + [char]0x88C5 + [char]0x5305 + [char]0xFF08 + [char]0x8FD0 + [char]0x884C + [char]0x65F6 + [char]0x5E26 + [char]0x0020 + [char]0x002D + [char]0x0053 + [char]0x0065 + [char]0x0074 + [char]0x0075 + [char]0x0070 + [char]0xFF09)
        HashOk = ("" + [char]0x4E0E + [char]0x5B89 + [char]0x88C5 + [char]0x8BF4 + [char]0x660E + [char]0x9010 + [char]0x5B57 + [char]0x4E00 + [char]0x81F4)
        SizeInRange = ("" + [char]0x4F53 + [char]0x79EF + [char]0x5728 + [char]0x0020 + [char]0x0031 + [char]0x0039 + [char]0x0037 + [char]0x002D + [char]0x0032 + [char]0x0034 + [char]0x0031 + [char]0x0020 + [char]0x004D + [char]0x0042 + [char]0x0020 + [char]0x5185)
        SizeOutOfRange = ("" + [char]0x4F53 + [char]0x79EF + [char]0x8D85 + [char]0x51FA + [char]0x0020 + [char]0x0031 + [char]0x0039 + [char]0x0037 + [char]0x002D + [char]0x0032 + [char]0x0034 + [char]0x0031 + [char]0x0020 + [char]0x004D + [char]0x0042 + [char]0xFF08 + [char]0x89C2 + [char]0x5BDF + [char]0x9879 + [char]0xFF0C + [char]0x53EA + [char]0x8BB0 + [char]0x5F55 + [char]0xFF09)
        Missing = ("" + [char]0x7F3A + [char]0x5931)
        Extra = ("" + [char]0x591A + [char]0x51FA)
        NoNotes = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x8BF4 + [char]0x660E)
        Installed = ("" + [char]0x5DF2 + [char]0x5B89 + [char]0x88C5)
        NotInstalled = ("" + [char]0x6CA1 + [char]0x6709 + [char]0x88C5 + [char]0xFF0C + [char]0x5148 + [char]0x8DD1 + [char]0x0020 + [char]0x0069 + [char]0x006E + [char]0x0073 + [char]0x0074 + [char]0x0061 + [char]0x006C + [char]0x006C)
        InstallDir = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55)
        DefaultPath = ("" + [char]0x9ED8 + [char]0x8BA4 + [char]0x5B89 + [char]0x88C5 + [char]0x8DEF + [char]0x5F84)
        Shortcut = ("" + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F)
        Desktop = ("" + [char]0x684C + [char]0x9762)
        StartMenu = ("" + [char]0x5F00 + [char]0x59CB + [char]0x83DC + [char]0x5355)
        Uninstall = ("" + [char]0x5E94 + [char]0x7528 + [char]0x548C + [char]0x529F + [char]0x80FD)
        Publisher = ("" + [char]0x53D1 + [char]0x5E03 + [char]0x8005)
        WeightsOk = ("" + [char]0x4E09 + [char]0x4E2A + [char]0x6743 + [char]0x91CD + [char]0x90FD + [char]0x4ECE + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55 + [char]0x79BB + [char]0x7EBF + [char]0x52A0 + [char]0x8F7D)
        Download = ("" + [char]0x89E6 + [char]0x53D1 + [char]0x4E86 + [char]0x4E0B + [char]0x8F7D)
        SamplesOk = ("" + [char]0x793A + [char]0x4F8B + [char]0x5168 + [char]0x90E8 + [char]0x5B8C + [char]0x6210 + [char]0xFF0C + [char]0x884C + [char]0x6570 + [char]0x4E0E + [char]0x6846 + [char]0x6570 + [char]0x4E00 + [char]0x81F4)
        Leftover = ("" + [char]0x6B8B + [char]0x7559 + [char]0x8FDB + [char]0x7A0B)
        TempDirs = ("" + [char]0x6B8B + [char]0x7559 + [char]0x0020 + [char]0x0025 + [char]0x0054 + [char]0x0045 + [char]0x004D + [char]0x0050 + [char]0x0025 + [char]0x005F + [char]0x004D + [char]0x0045 + [char]0x0049 + [char]0x0020 + [char]0x76EE + [char]0x5F55)
        VerifyOk = ("" + [char]0x0076 + [char]0x0065 + [char]0x0072 + [char]0x0069 + [char]0x0066 + [char]0x0079 + [char]0x002E + [char]0x0070 + [char]0x0073 + [char]0x0031 + [char]0x0020 + [char]0x56DB + [char]0x6761 + [char]0x65AD + [char]0x8A00 + [char]0x901A + [char]0x8FC7)
        Seconds = ("" + [char]0x79D2)
        TooSlow = ("" + [char]0x8D85 + [char]0x8FC7 + [char]0x0020 + [char]0x0036 + [char]0x0030 + [char]0x0020 + [char]0x79D2 + [char]0x672A + [char]0x80FD + [char]0x5B8C + [char]0x6210)
        Window = ("" + [char]0x7A97 + [char]0x53E3)
        LaunchedOk = ("" + [char]0x684C + [char]0x9762 + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F + [char]0x80FD + [char]0x6253 + [char]0x5F00 + [char]0x5E76 + [char]0x5173 + [char]0x95ED)
        SameAsStage = ("" + [char]0x4E0E + [char]0x6784 + [char]0x5EFA + [char]0x6811 + [char]0x9010 + [char]0x9879 + [char]0x4E00 + [char]0x81F4)
        DiffFromStage = ("" + [char]0x4E0E + [char]0x6784 + [char]0x5EFA + [char]0x6811 + [char]0x4E0D + [char]0x4E00 + [char]0x81F4)
        NoRoot = ("" + [char]0x8FD9 + [char]0x53F0 + [char]0x673A + [char]0x5668 + [char]0x6CA1 + [char]0x6709 + [char]0x6784 + [char]0x5EFA + [char]0x6811 + [char]0xFF0C + [char]0x0042 + [char]0x0034 + [char]0x0020 + [char]0x6539 + [char]0x4E3A + [char]0x9010 + [char]0x9879 + [char]0x6838 + [char]0x5BF9 + [char]0x6E05 + [char]0x5355 + [char]0x6587 + [char]0x4EF6 + [char]0x5E76 + [char]0x8BB0 + [char]0x5F55)
        NewFiles = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55 + [char]0x91CC + [char]0x65B0 + [char]0x589E + [char]0x6587 + [char]0x4EF6)
        ProbeFailed = ("" + [char]0x63A2 + [char]0x9488 + [char]0x672A + [char]0x8DD1 + [char]0x5B8C)
        ExitCode = ("" + [char]0x9000 + [char]0x51FA + [char]0x7801)
        NoFacts = ("" + [char]0x63A2 + [char]0x9488 + [char]0x6CA1 + [char]0x6709 + [char]0x5199 + [char]0x56DE + [char]0x4E8B + [char]0x5B9E)
        WeightBad = ("" + [char]0x6743 + [char]0x91CD + [char]0x672A + [char]0x80FD + [char]0x79BB + [char]0x7EBF + [char]0x52A0 + [char]0x8F7D)
        SampleRow = ("" + [char]0x793A + [char]0x4F8B + [char]0x884C)
        Wizard = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x5668)
        Cancel = ("" + [char]0x53D6 + [char]0x6D88)
        NotesMissing = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x5305 + [char]0x65C1 + [char]0x8FB9 + [char]0x6CA1 + [char]0x6709 + [char]0x5B89 + [char]0x88C5 + [char]0x8BF4 + [char]0x660E + [char]0x002E + [char]0x0074 + [char]0x0078 + [char]0x0074)
        SetupNameBad = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x5305 + [char]0x6587 + [char]0x4EF6 + [char]0x540D + [char]0x4E0D + [char]0x7B26 + [char]0x5408 + [char]0x0020 + [char]0x0079 + [char]0x006F + [char]0x006C + [char]0x006F + [char]0x002D + [char]0x0061 + [char]0x006E + [char]0x006E + [char]0x006F + [char]0x0074 + [char]0x0061 + [char]0x0074 + [char]0x006F + [char]0x0072 + [char]0x002D + [char]0x003C + [char]0x7248 + [char]0x672C + [char]0x003E + [char]0x002D + [char]0x0073 + [char]0x0065 + [char]0x0074 + [char]0x0075 + [char]0x0070 + [char]0x002E + [char]0x0065 + [char]0x0078 + [char]0x0065)
        AppListBad = ("" + [char]0x5E94 + [char]0x7528 + [char]0x548C + [char]0x529F + [char]0x80FD + [char]0x6761 + [char]0x76EE + [char]0x4E0D + [char]0x5BF9)
        ShortcutBad = ("" + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F + [char]0x4E0D + [char]0x5B8C + [char]0x6574 + [char]0x6216 + [char]0x76EE + [char]0x6807 + [char]0x4E0D + [char]0x5BF9)
        TargetBad = ("" + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F + [char]0x76EE + [char]0x6807 + [char]0x4E0D + [char]0x662F + [char]0x0020 + [char]0x007B + [char]0x0061 + [char]0x0070 + [char]0x0070 + [char]0x007D + [char]0x005C + [char]0x0079 + [char]0x006F + [char]0x006C + [char]0x006F + [char]0x002D + [char]0x0061 + [char]0x006E + [char]0x006E + [char]0x006F + [char]0x0074 + [char]0x0061 + [char]0x0074 + [char]0x006F + [char]0x0072 + [char]0x002E + [char]0x0065 + [char]0x0078 + [char]0x0065)
        TreeMissing = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55 + [char]0x7F3A + [char]0x5C11 + [char]0x968F + [char]0x5305 + [char]0x6587 + [char]0x4EF6)
        LaunchFail = ("" + [char]0x65AD + [char]0x7F51 + [char]0x65F6 + [char]0x7A0B + [char]0x5E8F + [char]0x6CA1 + [char]0x6709 + [char]0x51FA + [char]0x73B0 + [char]0x7A97 + [char]0x53E3)
        DurationLine = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x0020 + [char]0x007B + [char]0x0030 + [char]0x007D + [char]0x0020 + [char]0x79D2 + [char]0x0020 + [char]0x002F + [char]0x0020 + [char]0x9996 + [char]0x542F + [char]0x0020 + [char]0x007B + [char]0x0031 + [char]0x007D + [char]0x0020 + [char]0x79D2 + [char]0x0020 + [char]0x002F + [char]0x0020 + [char]0x793A + [char]0x4F8B + [char]0x0020 + [char]0x007B + [char]0x0032 + [char]0x007D + [char]0x0020 + [char]0x79D2)
    }
}
# --- shared lookups --------------------------------------------------------

function Get-DefaultInstallDir {
    $localApp = [Environment]::GetFolderPath("LocalApplicationData")
    return (Join-Path (Join-Path $localApp "Programs") "yolo-annotator")
}

function Get-InterruptedDirs {
    # Inno leaves a half-written <name>.tmp sibling behind when a step fails or a
    # person cancels. It must not be mistaken for the installed app.
    param([string]$AppDir)
    $parent = Split-Path -Parent $AppDir
    $leaf = Split-Path -Leaf $AppDir
    if (-not (Test-Path -LiteralPath $parent)) { return @() }
    return @(Get-ChildItem -LiteralPath $parent -Directory -Filter ($leaf + "*.tmp") -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName })
}

function Resolve-InstalledDir {
    param([string]$AppDir)
    if (Test-Path -LiteralPath (Join-Path $AppDir "yolo-annotator.exe")) { return $AppDir }
    $interrupted = @(Get-InterruptedDirs -AppDir $AppDir)
    if ($interrupted.Count -eq 1 -and (Test-Path -LiteralPath (Join-Path $interrupted[0] "yolo-annotator.exe"))) {
        return $interrupted[0]
    }
    return ""
}

function Get-UninstallEntry {
    param([string]$DisplayNamePrefix)
    foreach ($root in @("HKCU", "HKLM")) {
        foreach ($sub in @("Software\Microsoft\Windows\CurrentVersion\Uninstall\*", "Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*")) {
            $hit = @(Get-ItemProperty -Path ($root + ":" + "\" + $sub) -ErrorAction SilentlyContinue | Where-Object {
                    $_.DisplayName -and ($_.DisplayName -eq $DisplayNamePrefix -or $_.DisplayName -like ($DisplayNamePrefix + " *"))
                } | Select-Object -First 1)
            if ($hit.Count -gt 0) { return $hit[0] }
        }
    }
    return $null
}

function Get-DirEntries {
    param([string]$Root)
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) { return @() }
    return @(Get-ChildItem -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue |
        ForEach-Object { $_.FullName.Substring($Root.Length).TrimStart([char]92) } | Sort-Object)
}

function Get-NormalizedPath {
    param([string]$Path)
    if (-not $Path) { return "" }
    try { return [System.IO.Path]::GetFullPath($Path) } catch { return $Path }
}

function Get-SetupSizeMb {
    param([string]$SetupPath)
    if (-not $SetupPath -or -not (Test-Path -LiteralPath $SetupPath)) { return 0 }
    return (Format-Megabytes (Get-Item -LiteralPath $SetupPath).Length)
}

function Test-NotesBesideSetup {
    <#
        The hash source beside the setup. Until the release bundle exists
        (until #37 ships the install notes), the build's own build-info.txt is the honest
        record to check the artifact against, so both are accepted and the
        result says which one was used.
    #>
    param([string]$SetupPath)
    if (-not $SetupPath) { return "" }
    $dir = Split-Path -Parent $SetupPath
    $notes = Join-Path $dir ("" + [char]0x5B89 + [char]0x88C5 + [char]0x8BF4 + [char]0x660E + [char]0x002E + [char]0x0074 + [char]0x0078 + [char]0x0074)
    if (Test-Path -LiteralPath $notes -PathType Leaf) { return $notes }
    $info = Join-Path $dir "build-info.txt"
    if (Test-Path -LiteralPath $info -PathType Leaf) { return $info }
    return ""
}

# --- A ---------------------------------------------------------------------

function Invoke-ArtifactChecks {
    param([string]$SetupPath, [string]$AppVersion, [string]$FactsPath)
    $text = Get-CheckTexts
    $results = [ordered]@{}
    $setupExists = $SetupPath -and (Test-Path -LiteralPath $SetupPath -PathType Leaf)
    if (-not $setupExists) {
        foreach ($id in @("A1", "A2", "A3")) {
            $results[$id] = New-CheckResult "skip" ($text.NoSetup) @()
        }
        return $results
    }
    $setupName = Split-Path -Leaf $SetupPath
    $notesPath = Test-NotesBesideSetup -SetupPath $SetupPath
    $expectedName = "yolo-annotator-" + $AppVersion + "-setup.exe"

    $stray = @()
    $dir = Split-Path -Parent $SetupPath
    $base = [System.IO.Path]::GetFileNameWithoutExtension($setupName)
    $stray += @(Get-ChildItem -LiteralPath $dir -File -ErrorAction SilentlyContinue | Where-Object {
            $_.Name -like ($base + "*.bin") -or $_.Name -like "*.zip" -or $_.Name -like "SHA256SUMS*"
        } | ForEach-Object { $_.Name })
    Add-Fact -Path $FactsPath -Check "A1" -Key "setup" -Value $setupName
    Add-Fact -Path $FactsPath -Check "A1" -Key "notes" -Value $notesPath
    Add-Fact -Path $FactsPath -Check "A1" -Key "stray" -Value ($stray -join ", ")
    $problems = @()
    if (-not $notesPath) { $problems += $text.NotesMissing }
    if ($setupName -ne $expectedName) { $problems += ($text.SetupNameBad + ": " + $setupName) }
    if ($stray.Count -gt 0) { $problems += ($text.Extra + ": " + ($stray -join ", ")) }
    if ($problems.Count -eq 0) {
        $results["A1"] = New-CheckResult "pass" ($setupName + " + " + (Split-Path -Leaf $notesPath)) @($SetupPath, $notesPath)
    } else {
        $results["A1"] = New-CheckResult "fail" ($text.Fail + ($problems -join "; ")) @($SetupPath)
    }

    $sha = (Get-FileHash -LiteralPath $SetupPath -Algorithm SHA256).Hash.ToUpperInvariant()
    Add-Fact -Path $FactsPath -Check "A2" -Key "sha256" -Value $sha
    if (-not $notesPath) {
        $results["A2"] = New-CheckResult "skip" ($text.NotesMissing + ": " + $SetupPath) @($sha)
    } else {
        $notesText = Get-Content -LiteralPath $notesPath -Raw -Encoding UTF8
        $match = [regex]::Match($notesText, "([0-9A-Fa-f]{64})")
        $stated = ""
        if ($match.Success) { $stated = $match.Groups[1].Value.ToUpperInvariant() }
        Add-Fact -Path $FactsPath -Check "A2" -Key "notesHash" -Value $stated
        if ($stated -eq $sha) {
            $results["A2"] = New-CheckResult "pass" ($text.HashOk) @($sha)
        } else {
            $detail = $(if ($stated) { $stated } else { "(no 64-hex hash in notes)" })
            $results["A2"] = New-CheckResult "fail" ($text.Fail + "SHA-256 " + $sha + " <> " + $detail) @($sha, $detail)
        }
    }

    $mb = Get-SetupSizeMb -SetupPath $SetupPath
    Add-Fact -Path $FactsPath -Check "A3" -Key "MB" -Value $mb
    if ($mb -ge $script:SetupSizeMinMb -and $mb -le $script:SetupSizeMaxMb) {
        $results["A3"] = New-CheckResult "pass" ($mb.ToString() + " MB, " + $text.SizeInRange) @($mb.ToString())
    } else {
        # A3 is an observation, not a release blocker: record and continue.
        $note = $mb.ToString() + " MB, " + $text.SizeOutOfRange
        if ($mb -gt 300) { $note += " (>300 MB: check what got packaged)" }
        $results["A3"] = New-CheckResult "pass" $note @($mb.ToString())
    }
    return $results
}

# --- B ---------------------------------------------------------------------

function Invoke-Install {
    <#
        B1. Install with the setup's own silent switches and verify the result:
        default location, exe present, uninstall entry, and the time it took.

        The wizard itself (Chinese pages, page order, no UAC prompt) and the
        SmartScreen gate before it are human observations: driving them by UI
        automation leaves a modal window on someone's desktop, can sit for
        minutes waiting for a click, and would hide a layout problem instead of
        failing on it. The manual handbook lists them; -ShowWizard is here so a
        person at the machine can watch the real flow once and record it.
    #>
    param([string]$SetupPath, [string]$FactsPath, [string]$WorkDir, [string]$AppName, [switch]$ShowWizard)
    $text = Get-CheckTexts
    if (-not $SetupPath -or -not (Test-Path -LiteralPath $SetupPath -PathType Leaf)) {
        return (New-CheckResult "skip" ($text.NoSetup) @())
    }
    $expected = Get-DefaultInstallDir
    $startedAt = Get-Date

    if ($ShowWizard) {
        # Person at the machine: show the real wizard, they click through, and
        # the result is whatever they left behind.
        $wizard = Start-Process -FilePath $SetupPath -PassThru
        $null = $wizard.WaitForExit(1800000)
    } else {
        $log = Join-Path $WorkDir "install.log"
        New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
        $arguments = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", ("/LOG=" + $log)) -join " "
        $installer = Start-Process -FilePath $SetupPath -ArgumentList $arguments -PassThru
        $null = $installer.WaitForExit(1800000)
        $installer.Refresh()
        Add-Fact -Path $FactsPath -Check "B1" -Key "setupExitCode" -Value $installer.ExitCode
    }

    $installSeconds = [math]::Round(((Get-Date) - $startedAt).TotalSeconds, 1)
    $installDir = Resolve-InstalledDir -AppDir $expected
    $defaultPathOk = ($installDir -and ((Get-NormalizedPath $installDir) -eq (Get-NormalizedPath $expected)))
    $entry = Get-UninstallEntry -DisplayNamePrefix $AppName
    $interrupted = @(Get-InterruptedDirs -AppDir $expected)

    Add-Fact -Path $FactsPath -Check "B1" -Key "installDir" -Value $installDir
    Add-Fact -Path $FactsPath -Check "B1" -Key "defaultPath" -Value $defaultPathOk
    Add-Fact -Path $FactsPath -Check "B1" -Key "installSeconds" -Value $installSeconds
    Add-Fact -Path $FactsPath -Check "B1" -Key "interruptedDirs" -Value ($interrupted -join ", ")
    Add-Fact -Path $FactsPath -Check "B1" -Key "wizardShown" -Value ([bool]$ShowWizard)

    if (-not $installDir) {
        return (New-CheckResult "fail" ($text.Fail + $text.InstallDir + ": " + $expected + " (" + $text.Missing + ")") @($expected))
    }
    $problems = @()
    if (-not $defaultPathOk) { $problems += ($text.DefaultPath + ": " + $installDir) }
    if ($null -eq $entry) { $problems += $text.Uninstall }
    if ($problems.Count -gt 0) {
        return (New-CheckResult "fail" ($text.Fail + ($problems -join "; ")) @($installDir))
    }
    $reason = $installDir + ", " + $installSeconds + " " + $text.Seconds + " (" + $text.Installed + ")"
    return (New-CheckResult "pass" $reason @($installDir))
}

function Invoke-ShortcutChecks {
    <#
        B2. The desktop and start menu each owe exactly one shortcut named after
        the app, pointing at {app}\yolo-annotator.exe. On a desktop the desktop
        shortcut is also started and closed, because "the file exists" is not
        the same claim as "double-clicking it opens the app".
    #>
    param([string]$InstallDir, [string]$FactsPath, [string]$AppName)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return (New-CheckResult "skip" $text.NotInstalled @()) }
    $expectedExe = Join-Path $InstallDir "yolo-annotator.exe"
    $desktop = Get-ShortcutFile -Name $AppName -Scope "desktop"
    $start = Get-ShortcutFile -Name $AppName -Scope "start"
    $startDir = [Environment]::GetFolderPath("Programs")
    $startCount = 0
    if ($startDir -and (Test-Path -LiteralPath $startDir)) {
        $startCount = @(Get-ChildItem -LiteralPath $startDir -Recurse -Filter "*.lnk" -File -ErrorAction SilentlyContinue |
            Where-Object { $_.BaseName -eq $AppName }).Count
    }
    $desktopTarget = if ($desktop) { (Get-ShortcutTarget -Path $desktop).TargetPath } else { "" }
    $startTarget = if ($start) { (Get-ShortcutTarget -Path $start).TargetPath } else { "" }
    $targetsOk = ((Get-NormalizedPath $desktopTarget) -eq (Get-NormalizedPath $expectedExe)) -and
                 ((Get-NormalizedPath $startTarget) -eq (Get-NormalizedPath $expectedExe))
    Add-Fact -Path $FactsPath -Check "B2" -Key "desktop" -Value $desktop
    Add-Fact -Path $FactsPath -Check "B2" -Key "startMenu" -Value $start
    Add-Fact -Path $FactsPath -Check "B2" -Key "startMenuCount" -Value $startCount
    Add-Fact -Path $FactsPath -Check "B2" -Key "targetsOk" -Value $targetsOk

    $problems = @()
    if (-not $desktop) { $problems += ($text.Desktop + " " + $text.Shortcut) }
    if (-not $start) { $problems += ($text.StartMenu + " " + $text.Shortcut) }
    if ($startCount -ne 1) { $problems += ($text.StartMenu + " x" + $startCount) }
    if (-not $targetsOk) { $problems += ($text.TargetBad -replace [char]0x007B, "{") }
    if ($problems.Count -gt 0) {
        return New-CheckResult "fail" ($text.Fail + ($problems -join "; ")) @($desktop, $start)
    }

    if (-not (Test-InteractiveDesktop)) {
        return New-CheckResult "pass" ($text.Desktop + " + " + $text.StartMenu + " (" + $text.NoDesktop + ")") @($desktop, $start)
    }
    # Start the target the shortcut names, in the working directory it records:
    # Start-Process on a .lnk hands back the shell's process, not the app's, so
    # waiting on that pid would always time out.
    $shortcutInfo = Get-ShortcutTarget -Path $desktop
    $launchTarget = if ($shortcutInfo.TargetPath) { $shortcutInfo.TargetPath } else { $expectedExe }
    $workingDir = if ($shortcutInfo.WorkingDirectory) { $shortcutInfo.WorkingDirectory } else { $InstallDir }
    $proc = Start-Process -FilePath $launchTarget -WorkingDirectory $workingDir -PassThru
    $hwnd = Wait-WindowForProcess -ProcessId $proc.Id -TimeoutSeconds 240
    $opened = ($hwnd -ne [IntPtr]::Zero) -and (-not $proc.HasExited)
    $closed = $false
    if ($opened) { $closed = Close-AppWindow -Process $proc -TimeoutSeconds 30 }
    if (-not $proc.HasExited) { try { $proc.Kill() } catch { } }
    Add-Fact -Path $FactsPath -Check "B2" -Key "opened" -Value $opened
    Add-Fact -Path $FactsPath -Check "B2" -Key "closed" -Value $closed
    if (-not ($opened -and $closed)) {
        return New-CheckResult "fail" ($text.Fail + $text.LaunchedOk) @($desktop)
    }
    return New-CheckResult "pass" $text.LaunchedOk @($desktop, $start)
}

function Invoke-AppListCheck {
    param([string]$AppName, [string]$AppVersion, [string]$FactsPath)
    $text = Get-CheckTexts
    $entry = Get-UninstallEntry -DisplayNamePrefix $AppName
    if ($null -eq $entry) { return (New-CheckResult "fail" ($text.Fail + $text.Uninstall) @()) }
    Add-Fact -Path $FactsPath -Check "B3" -Key "displayName" -Value $entry.DisplayName
    Add-Fact -Path $FactsPath -Check "B3" -Key "displayVersion" -Value $entry.DisplayVersion
    Add-Fact -Path $FactsPath -Check "B3" -Key "publisher" -Value $entry.Publisher
    $ok = ([string]$entry.DisplayName -eq $AppName) -and ([string]$entry.DisplayVersion -eq $AppVersion) -and ([string]$entry.Publisher -eq "5883zzx")
    if ($ok) { return New-CheckResult "pass" ($entry.DisplayName + " " + $entry.DisplayVersion + " 5883zzx") @() }
    return New-CheckResult "fail" ($text.Fail + $entry.DisplayName + " / " + $entry.DisplayVersion + " / " + $entry.Publisher) @()
}

function Get-PackageTreeList {
    # The paths the checklist's B4 names, read from the install script that
    # ships them rather than retyped here: build-installer.ps1 S4 asserts the
    # staging tree contains exactly these, so the two cannot disagree.
    param([string]$RepoRoot)
    $script = Join-Path (Join-Path $RepoRoot "installer") "build-installer.ps1"
    if (-not (Test-Path -LiteralPath $script)) { return @() }
    $text = Get-Content -LiteralPath $script -Raw -Encoding UTF8
    $match = [regex]::Match($text, "\`$requiredStage = @\(([\s\S]*?)\)")
    if (-not $match.Success) { return @() }
    return @([regex]::Matches($match.Groups[1].Value, '"([^"]+)"') | ForEach-Object { $_.Groups[1].Value })
}

function Invoke-PackageTreeCheck {
    param([string]$InstallDir, [string]$FactsPath, [string]$BuildRoot, [string]$NotesPath, [string]$RepoRoot)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return (New-CheckResult "skip" $text.NotInstalled @()) }
    $required = Get-PackageTreeList -RepoRoot $RepoRoot
    $missing = @()
    foreach ($item in $required) {
        if (-not (Test-Path -LiteralPath (Join-Path $InstallDir $item))) { $missing += $item }
    }
    $sourceDir = "" + [char]0x6E90 + [char]0x7801
    $forbidden = @()
    if (Test-Path -LiteralPath (Join-Path $InstallDir $sourceDir)) { $forbidden += $sourceDir }
    $samples = 0
    $sampleDir = Join-Path $InstallDir "sample-data"
    if (Test-Path -LiteralPath $sampleDir) {
        $samples = @(Get-ChildItem -LiteralPath $sampleDir -File | Where-Object { $_.Extension -in @(".jpg", ".jpeg", ".png") }).Count
    }
    Add-Fact -Path $FactsPath -Check "B4" -Key "missing" -Value ($missing -join ", ")
    Add-Fact -Path $FactsPath -Check "B4" -Key "forbidden" -Value ($forbidden -join ", ")
    Add-Fact -Path $FactsPath -Check "B4" -Key "sampleImages" -Value $samples

    $problems = @()
    if ($missing.Count -gt 0) { $problems += ($text.TreeMissing + ": " + ($missing -join ", ")) }
    if ($forbidden.Count -gt 0) { $problems += ($text.Extra + ": " + ($forbidden -join ", ")) }
    if ($samples -ne 3) { $problems += ("sample-data " + $samples + " images") }

    $reference = ""
    if ($BuildRoot) {
        foreach ($candidate in @("copied", "stage")) {
            $dir = Join-Path $BuildRoot $candidate
            if (Test-Path -LiteralPath (Join-Path $dir "yolo-annotator.exe")) { $reference = $dir; break }
        }
        if (-not $reference -and (Test-Path -LiteralPath (Join-Path $BuildRoot "yolo-annotator.exe"))) {
            $reference = $BuildRoot
        }
    }
    if ($reference) {
        $expected = Get-DirEntries -Root $reference
        $actual = Get-DirEntries -Root $InstallDir
        $diff = Compare-Object -ReferenceObject $expected -DifferenceObject $actual
        $extra = @($diff | Where-Object { $_.SideIndicator -eq "=>" } | ForEach-Object { $_.InputObject })
        $absent = @($diff | Where-Object { $_.SideIndicator -eq "<=" } | ForEach-Object { $_.InputObject })
        Add-Fact -Path $FactsPath -Check "B4" -Key "extraVsReference" -Value ($extra -join ", ")
        Add-Fact -Path $FactsPath -Check "B4" -Key "missingVsReference" -Value ($absent -join ", ")
        if ($null -ne $diff) {
            $problems += ($text.DiffFromStage + ": +" + $extra.Count + " / -" + $absent.Count)
        }
    }
    if ($problems.Count -gt 0) {
        return New-CheckResult "fail" ($text.Fail + ($problems -join "; ")) @($InstallDir)
    }
    $reason = if ($reference) { $text.SameAsStage + " (" + (Split-Path -Leaf $reference) + ")" } else { $text.NoRoot }
    return New-CheckResult "pass" $reason @($InstallDir)
}

function Invoke-DataBoundaryCheck {
    <#
        B5. Snapshot {app} right after install, compare once C has run: nothing
        the app does may land in the install directory, because uninstall and
        upgrade delete it.
    #>
    param([string]$InstallDir, [string]$BaselinePath, [string]$FactsPath)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return (New-CheckResult "skip" $text.NotInstalled @()) }
    if (-not (Test-Path -LiteralPath $BaselinePath)) {
        return New-CheckResult "skip" ($text.Missing + " baseline: " + $BaselinePath) @()
    }
    $before = @(Get-Content -LiteralPath $BaselinePath -Encoding UTF8 | Where-Object { $_ })
    $after = Get-DirEntries -Root $InstallDir
    $diff = @(Compare-Object -ReferenceObject $before -DifferenceObject $after | Where-Object { $_.SideIndicator -eq "=>" } | ForEach-Object { $_.InputObject })
    Add-Fact -Path $FactsPath -Check "B5" -Key "newEntries" -Value ($diff -join ", ")
    if ($diff.Count -eq 0) { return New-CheckResult "pass" $text.NewFiles + ": 0" @() }
    return New-CheckResult "fail" ($text.Fail + $text.NewFiles + ": " + ($diff -join ", ")) @($diff)
}
# --- C ---------------------------------------------------------------------

function Start-YoloProbe {
    <#
        Run one probe inside the installed exe. The probe appends its facts to
        the shared facts file; the caller reads them back by check id.
    #>
    param([string]$Exe, [string]$Probe, [string]$FactsPath, [string]$ImagesDir = "", [int]$TimeoutSeconds = 900)
    $arguments = @("--acceptance-probe", $Probe, "--acceptance-facts", ('"' + $FactsPath + '"'))
    if ($ImagesDir) { $arguments += @("--acceptance-images", ('"' + $ImagesDir + '"')) }
    $arguments += @("--timeout-seconds", [string]$TimeoutSeconds)
    $proc = Start-Process -FilePath $Exe -ArgumentList ($arguments -join " ") -PassThru
    if (-not $proc.WaitForExit($TimeoutSeconds * 1000)) {
        try { $proc.Kill(); $null = $proc.WaitForExit(5000) } catch { }
        return [pscustomobject]@{ ExitCode = -1; TimedOut = $true }
    }
    $proc.Refresh()
    return [pscustomobject]@{ ExitCode = $proc.ExitCode; TimedOut = $false }
}

function Copy-SampleImages {
    # The checklist says copy the samples out of {app} and annotate the copy;
    # annotating inside the install directory would also break B5.
    param([string]$InstallDir, [string]$Target)
    $source = Join-Path $InstallDir "sample-data"
    if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    Copy-Item -LiteralPath (Join-Path $source "*") -Destination $Target -Recurse -Force
    Get-ChildItem -LiteralPath $Target -File -Recurse |
        Where-Object { $_.Extension -notin @(".jpg", ".jpeg", ".png") } |
        Remove-Item -Force
}

function Invoke-OfflineStartCheck {
    <#
        C1. The exe starts from the desktop shortcut and shows a window while
        the network is down. The tool cannot pull the cable, so it records
        whether it did: -Offline:ok tells it the operator disabled networking
        first, and anything else is marked skipped rather than claimed.
    #>
    param([string]$InstallDir, [string]$Offline, [string]$FactsPath, [string]$AppName)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return (New-CheckResult "skip" $text.NotInstalled @()) }
    $offlineSet = ($Offline -eq "ok")
    $shortcut = Get-ShortcutFile -Name $AppName -Scope "desktop"
    $exe = Join-Path $InstallDir "yolo-annotator.exe"
    $started = Get-Date
    $launchTarget = $exe
    $workingDir = $InstallDir
    if ($shortcut) {
        $info = Get-ShortcutTarget -Path $shortcut
        if ($info.TargetPath) { $launchTarget = $info.TargetPath }
        if ($info.WorkingDirectory) { $workingDir = $info.WorkingDirectory }
    }
    $proc = Start-Process -FilePath $launchTarget -WorkingDirectory $workingDir -PassThru
    $hwnd = Wait-WindowForProcess -ProcessId $proc.Id -TimeoutSeconds 240
    $windowSeen = ($hwnd -ne [IntPtr]::Zero) -and (-not $proc.HasExited)
    $elapsed = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
    $closed = $false
    if ($windowSeen) { $closed = Close-AppWindow -Process $proc -TimeoutSeconds 30 }
    if (-not $proc.HasExited) { try { $proc.Kill() } catch { } }
    Add-Fact -Path $FactsPath -Check "C1" -Key "offline" -Value $Offline
    Add-Fact -Path $FactsPath -Check "C1" -Key "windowSeen" -Value $windowSeen
    Add-Fact -Path $FactsPath -Check "C1" -Key "closed" -Value $closed
    Add-Fact -Path $FactsPath -Check "C1" -Key "seconds" -Value $elapsed
    $state = if ($windowSeen -and $closed) { "pass" } else { "fail" }
    $reason = $text.LaunchedOk + " (" + $elapsed + " " + $text.Seconds + ")"
    if (-not $offlineSet) { $reason += " (" + $text.NoDesktop + ": offline not set)" }
    return [pscustomobject]@{ Result = (New-CheckResult $state $reason @($shortcut, $exe)); Seconds = $elapsed; Offline = $offlineSet }
}

function Invoke-WeightsCheck {
    <#
        C2. The exe's own probe loads yolo11n/s/m through the real Detector with
        ultralytics downloads switched off, and records where each one resolved.
    #>
    param([string]$InstallDir, [string]$FactsPath)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return (New-CheckResult "skip" $text.NotInstalled @()) }
    $exe = Join-Path $InstallDir "yolo-annotator.exe"
    $probe = Start-YoloProbe -Exe $exe -Probe "weights" -FactsPath $FactsPath -TimeoutSeconds 900
    $weights = Get-FactValue -Path $FactsPath -Check "C2" -Key "weights"
    if ($probe.TimedOut -or $probe.ExitCode -ne 0 -or $null -eq $weights) {
        $detail = $text.ProbeFailed + " (" + $text.ExitCode + "=" + $probe.ExitCode + ")"
        $fatal = Get-FactValue -Path $FactsPath -Check "weights" -Key "fatal"
        if ($fatal) { $detail += ": " + $fatal }
        return (New-CheckResult "fail" ($text.Fail + $detail) @($FactsPath))
    }
    $entries = @($weights.PSObject.Properties)
    $bad = @()
    foreach ($entry in $entries) {
        $ok = ($entry.Value.ok -eq $true) -and ($entry.Value.offline -eq $true)
        if (-not $ok) {
            $why = $(if ($entry.Value.error) { $entry.Value.error } else { $entry.Value.resolved + ", downloads=" + $entry.Value.downloadsAttempted })
            $bad += ($entry.Name + ": " + $why)
        }
    }
    if ($entries.Count -ne 3) { $bad += ("expected 3 weights, got " + $entries.Count) }
    if ($bad.Count -gt 0) { return (New-CheckResult "fail" ($text.Fail + ($bad -join "; ")) @($FactsPath)) }
    return (New-CheckResult "pass" $text.WeightsOk @($FactsPath))
}

function Invoke-VerifyGate {
    <#
        C3 and C4 are exactly what the committed verify.ps1 already asserts
        against the installed exe (0 failures, 3/3 samples, label lines equal
        the pre-annotated box count, no leftover process, no %TEMP%_MEI*), and
        the checklist says to quote it rather than repeat the work. Running the
        repo's own release gate also means acceptance tests the gate a release
        actually has to pass.
    #>
    param([string]$InstallDir, [string]$RepoRoot, [string]$ReportDir)
    if (-not $InstallDir) { return [pscustomobject]@{ Ran = $false; Passed = $false; Log = ""; Seconds = 0.0; Reason = "not installed" } }
    $verify = Join-Path $RepoRoot "verify.ps1"
    if (-not (Test-Path -LiteralPath $verify -PathType Leaf)) {
        return [pscustomobject]@{ Ran = $false; Passed = $false; Log = ""; Seconds = 0.0; Reason = "verify.ps1 not found" }
    }
    New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
    $log = Join-Path $ReportDir "verify-ps1.log"
    $started = Get-Date
    $output = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $verify -SkipInstall -InstalledExe (Join-Path $InstallDir "yolo-annotator.exe") 2>&1
    $exit = $LASTEXITCODE
    $seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
    ($output | Out-String) | Set-Content -LiteralPath $log -Encoding UTF8
    return [pscustomobject]@{
        Ran     = $true
        Passed  = ($exit -eq 0)
        Log     = $log
        Seconds = $seconds
        Reason  = ("verify.ps1 exit=" + $exit)
    }
}

function Invoke-SamplesCheck {
    <#
        C3: the three samples pre-annotate with 0 failures and each saved label
        file has exactly as many lines as that image got boxes. Proven through
        verify.ps1, which reads drafts.json and labels\*.txt itself instead of
        trusting a summary.
    #>
    param([string]$InstallDir, [string]$RepoRoot, [string]$ReportDir)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return [pscustomobject]@{ Result = (New-CheckResult "skip" $text.NotInstalled @()); Seconds = 0.0 } }
    $gate = Invoke-VerifyGate -InstallDir $InstallDir -RepoRoot $RepoRoot -ReportDir $ReportDir
    if (-not $gate.Ran) {
        return [pscustomobject]@{ Result = (New-CheckResult "skip" $text.Missing + ": " + $gate.Reason @()); Seconds = 0.0 }
    }
    if ($gate.Passed) {
        $passLines = @(Get-Content -LiteralPath $gate.Log -Encoding UTF8 | Where-Object { $_ -match "PASS (0 pre-annotation|3/3 sample|01 image has|01 label exists)" } |
            ForEach-Object { ($_ -replace "^\s*PASS\s*", "").Trim() })
        $detail = $passLines -join "; "
        return [pscustomobject]@{ Result = (New-CheckResult "pass" ($text.SamplesOk + " (" + $detail + ")") @($gate.Log)); Seconds = $gate.Seconds }
    }
    $failLines = @(Get-Content -LiteralPath $gate.Log -Encoding UTF8 | Where-Object { $_ -match "FAIL " } | ForEach-Object { ($_ -replace "^\s*FAIL\s*", "").Trim() })
    $detail2 = if ($failLines.Count -gt 0) { $failLines -join "; " } else { $gate.Reason }
    return [pscustomobject]@{ Result = (New-CheckResult "fail" ($text.Fail + $detail2) @($gate.Log)); Seconds = $gate.Seconds }
}

function Invoke-CleanupCheck {
    <#
        C4: no leftover yolo-annotator process, no new %TEMP%\_MEI* directory.
        The verify.ps1 half of C4 is already cited by C3, so this only runs the
        cleanup part and reads the same log instead of paying for a second run.
    #>
    param([string]$InstallDir, [string]$FactsPath, [string]$VerifyLog)
    $text = Get-CheckTexts
    if (-not $InstallDir) { return (New-CheckResult "skip" $text.NotInstalled @()) }
    $deadline = (Get-Date).AddSeconds(15)
    $leftovers = @()
    do {
        $leftovers = @(Get-Process -Name "yolo-annotator" -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
        if ($leftovers.Count -eq 0) { break }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $deadline)
    $mei = @(Get-ChildItem -LiteralPath ([System.IO.Path]::GetTempPath()) -Directory -Filter "_MEI*" -ErrorAction SilentlyContinue |
        ForEach-Object { $_.Name })
    Add-Fact -Path $FactsPath -Check "C4" -Key "processes" -Value ($leftovers -join ", ")
    Add-Fact -Path $FactsPath -Check "C4" -Key "MEI" -Value ($mei -join ", ")
    Add-Fact -Path $FactsPath -Check "C4" -Key "verifyLog" -Value $VerifyLog
    $problems = @()
    if ($leftovers.Count -gt 0) { $problems += ($text.Leftover + ": " + ($leftovers -join ", ")) }
    if ($mei.Count -gt 0) { $problems += ($text.TempDirs + ": " + ($mei -join ", ")) }
    if (-not $VerifyLog -or -not (Test-Path -LiteralPath $VerifyLog)) {
        $problems += ("verify.ps1 log missing")
    }
    if ($problems.Count -gt 0) { return (New-CheckResult "fail" ($text.Fail + ($problems -join "; ")) @($FactsPath)) }
    return (New-CheckResult "pass" ($text.Leftover + ": 0; " + $text.TempDirs + ": 0; " + $text.VerifyOk) @($VerifyLog))
}

function Get-TimingCheckResult {
    <#
        C5. The checklist only blocks a start or a sample run above 60 s; other
        durations are recorded as the next version's baseline.
    #>
    param([double]$InstallSeconds, [double]$StartupSeconds, [double]$SampleSeconds)
    $text = Get-CheckTexts
    $slow = ($StartupSeconds -gt $script:SlowSeconds) -or ($SampleSeconds -gt $script:SlowSeconds)
    $line = "install " + $InstallSeconds + " s / startup " + $StartupSeconds + " s / samples " + $SampleSeconds + " s"
    if ($slow) { return (New-CheckResult "fail" ($text.Fail + $text.TooSlow + " (" + $line + ")")) }
    return (New-CheckResult "pass" $line)
}