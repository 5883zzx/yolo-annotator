#requires -Version 5.1
<#
.SYNOPSIS
    Turn the run state into the checklist's result table (ticket #35).

.DESCRIPTION
    Two outputs, one source of truth (state.json + verdict computed here):

      build\acceptance\<machine>.md       one machine's verdict table, ASCII-only
      docs/installer/clean-machine-acceptance-results.md
                                          the shared table, one column per machine

    The shared table is owned by section 5 of the checklist. This file fills
    only the column of the machine that ran, leaves the other column as it
    found it, and replaces its own evidence block. Re-running a machine must
    never silently flip the other machine's verdict.

    A row the tool did not run is not-run; a row it could not run on this
    machine says so in the evidence, never passed.
#>

Set-StrictMode -Version Latest

$script:StatusLabels = @{
    pass = ("" + [char]0x901A + [char]0x8FC7)
    fail = ("" + [char]0x5931 + [char]0x8D25)
    skip = ("" + [char]0x672A + [char]0x6267 + [char]0x884C)
}

function Get-ColumnIndex {
    # Section 5's header is: id | item | blocker | Win11 | Win10 | evidence
    # so the machine columns are 3 and 4 once the leading/trailing pipes are
    # stripped.
    param([string]$Machine)
    if ($Machine -eq "win10") { return 4 }
    return 3
}

function Format-CellText {
    param($Text)
    if ($null -eq $Text) { return "" }
    $clean = ([string]$Text).Replace([string][char]124, "/")
    $clean = $clean -replace "(\r?\n)+", " "
    return $clean
}

function Get-RowStatus {
    param($State, [string]$Id)
    $status = Get-StateValue $State $Id "status"
    if (-not $status) { return "skip" }
    return [string]$status
}

function Get-RowEvidenceLines {
    param($State, [string]$Id)
    $lines = @()
    $reason = Get-StateValue $State $Id "reason"
    if ($reason) { $lines += $reason }
    $evidence = Get-StateValue $State $Id "evidence"
    foreach ($item in @($evidence)) { if ($item) { $lines += [string]$item } }
    return $lines
}

function Write-MachineResult {
    <#
        One machine's verdict table, ASCII-only so it survives any console or
        editor. Used by report and by the commit step.
    #>
    param($State, [string]$Path, [string]$AppVersion)
    $rows = Get-RowTable
    $machine = [string]$State.machine
    $sb = New-Object System.Text.StringBuilder
    $null = $sb.AppendLine("# acceptance " + $machine)
    $null = $sb.AppendLine("")
    $null = $sb.AppendLine("- version: " + $AppVersion)
    $null = $sb.AppendLine("- setup: " + (Get-StateValue $State "A1" "setup"))
    $null = $sb.AppendLine("- updated: " + [string]$State.updated)
    $null = $sb.AppendLine("")
    $null = $sb.AppendLine("| id | blocker | status | reason |")
    $null = $sb.AppendLine("| --- | --- | --- | --- |")
    foreach ($id in @($rows.Keys)) {
        $row = $rows[$id]
        $status = Get-RowStatus -State $State -Id $id
        $label = $script:StatusLabels[$status]
        $reason = (Get-RowEvidenceLines -State $State -Id $id) -join "; "
        $null = $sb.AppendLine("| " + $id + " | " + $(if ($row.Blocker) { "yes" } else { "no" }) + " | " + $label + " | " + (Format-CellText $reason) + " |")
    }
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    [System.IO.File]::WriteAllText($Path, $sb.ToString(), (New-Object System.Text.UTF8Encoding($false)))
    return $Path
}

function Update-ChecklistResults {
    <#
        Fill this machine's column in section 5 of the checklist. Everything
        else in the file - the other column, the prose, another machine's
        evidence block - is preserved byte for byte.
    #>
    param($State, [string]$Path)
    $rows = Get-RowTable
    $machine = [string]$State.machine
    $column = Get-ColumnIndex -Machine $machine
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        return [pscustomobject]@{ Written = $false; Reason = "checklist not found: $Path" }
    }
    $content = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($line in ($content -split "\r?\n")) { $lines.Add($line) | Out-Null }

    $headerIndex = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match ("^" + [char]124 + "[char92]s*" + [char]0x7F16 + [char]0x53F7 + "[char92]s*" + [char]124)) { $headerIndex = $i; break }
    }
    if ($headerIndex -lt 0) {
        return [pscustomobject]@{ Written = $false; Reason = "section 5 header not found" }
    }
    $changed = 0
    for ($i = $headerIndex + 2; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($line -notmatch "^\|\s*([A-F][0-9])\s*\|") { continue }
        $id = $Matches[1]
        $cells = $line.Trim().TrimStart([char]124).TrimEnd([char]124).Split([char]124)
        if ($cells.Count -lt 6) { continue }
        $status = Get-RowStatus -State $State -Id $id
        $cells[$column] = " " + $script:StatusLabels[$status] + " "
        $rebuilt = "|" + ($cells -join "|") + "|"
        if ($rebuilt -ne $line) { $changed++; $lines[$i] = $rebuilt }
    }

    $begin = "<!-- acceptance:evidence:" + $machine + " begin -->"
    $end = "<!-- acceptance:evidence:" + $machine + " end -->"
    $out = [System.Collections.Generic.List[string]]::new()
    $inside = $false
    foreach ($line in $lines) {
        if ($line -eq $begin) { $inside = $true; continue }
        if ($line -eq $end) { $inside = $false; continue }
        if (-not $inside) { $out.Add($line) | Out-Null }
    }
    while (($out.Count -gt 0) -and ($out[$out.Count - 1].Trim() -eq "")) { $out.RemoveAt($out.Count - 1) }
    $out.Add("") | Out-Null
    $out.Add($begin) | Out-Null
    $out.Add("") | Out-Null
    $out.Add("### " + (Get-MachineLabel -Machine $machine) + " results") | Out-Null
    $out.Add("") | Out-Null
    $out.Add("| id | status | evidence |") | Out-Null
    $out.Add("| --- | --- | --- |") | Out-Null
    foreach ($id in @($rows.Keys)) {
        $status = Get-RowStatus -State $State -Id $id
        $evidence = (Get-RowEvidenceLines -State $State -Id $id) -join "<br>"
        $out.Add("| " + $id + " | " + $script:StatusLabels[$status] + " | " + (Format-CellText $evidence) + " |") | Out-Null
    }
    $out.Add("") | Out-Null
    $out.Add("- state: " + (Format-CellText $State.PSObject.Properties["machine"].Value) + " @ " + [string]$State.updated) | Out-Null
    $out.Add($end) | Out-Null

    $newContent = ($out -join [Environment]::NewLine) + [Environment]::NewLine
    [System.IO.File]::WriteAllText($Path, $newContent, (New-Object System.Text.UTF8Encoding($false)))
    return [pscustomobject]@{ Written = $true; Changed = $changed; Reason = "" }
}

function Get-BlockerSummary {
    param($State)
    $rows = Get-RowTable
    $blocked = @()
    $failed = @()
    $pending = @()
    foreach ($id in @($rows.Keys)) {
        $status = Get-RowStatus -State $State -Id $id
        if ($status -eq "fail") {
            $failed += $id
            if ($rows[$id].Blocker) { $blocked += $id }
        }
        if ($status -eq "skip" -and $rows[$id].Blocker) { $pending += $id }
    }
    return [pscustomobject]@{
        BlockingFailed = $blocked
        Failed         = $failed
        BlockingNotRun = $pending
    }
}