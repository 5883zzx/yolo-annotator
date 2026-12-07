#requires -Version 5.1
<#
.SYNOPSIS
    The checklist as data for the A-C acceptance tool (ticket #35).

.DESCRIPTION
    Rows, titles and blocker flags mirror docs/installer/clean-machine-acceptance.md
    section 5; tests/test_acceptance.py fails if either side drifts. The tool
    automates A, B and C only. D/E/F need a second clean machine (D4 a second
    local account), and G belongs to #36, so they are listed in
    installer/acceptance/manual-acceptance.md for a person to run.

    Numeric thresholds come from the checklist, not from this file's author:
    A3 wants 197-241 MB and C5 blocks only above 60 s.

    Chinese strings are written as __MSG_ markers and resolved below into
    code-point expressions, so the script file itself stays pure ASCII: the
    build machine's code page and git's autocrlf cannot silently rewrite them.
#>

Set-StrictMode -Version Latest

$script:SetupSizeMinMb = 197
$script:SetupSizeMaxMb = 241
$script:SlowSeconds = 60

# A, B and C are the groups this tool runs; D/E/F are manual-acceptance.md.
$script:Automation = [pscustomobject]@{
    Automated = @("A", "B", "C")
    Manual    = @("D", "E", "F")
}

function Get-RowTable {
    $script:RowTable = [ordered]@{
        A1 = @{ Title = ("" + [char]0x6587 + [char]0x4EF6 + [char]0x540D + [char]0x4E0E + [char]0x5206 + [char]0x53D1 + [char]0x7269); Blocker = $true }
        A2 = @{ Title = ("" + [char]0x0053 + [char]0x0048 + [char]0x0041 + [char]0x002D + [char]0x0032 + [char]0x0035 + [char]0x0036); Blocker = $true }
        A3 = @{ Title = ("" + [char]0x4F53 + [char]0x79EF); Blocker = $false }
        B1 = @{ Title = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x4E3B + [char]0x6D41 + [char]0x7A0B); Blocker = $true }
        B2 = @{ Title = ("" + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F); Blocker = $true }
        B3 = @{ Title = ("" + [char]0x5E94 + [char]0x7528 + [char]0x548C + [char]0x529F + [char]0x80FD + [char]0x6761 + [char]0x76EE); Blocker = $true }
        B4 = @{ Title = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55 + [char]0x5185 + [char]0x5BB9); Blocker = $true }
        B5 = @{ Title = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55 + [char]0x6570 + [char]0x636E + [char]0x8FB9 + [char]0x754C); Blocker = $true }
        C1 = @{ Title = ("" + [char]0x65AD + [char]0x7F51 + [char]0x9996 + [char]0x542F); Blocker = $true }
        C2 = @{ Title = ("" + [char]0x4E09 + [char]0x4E2A + [char]0x6743 + [char]0x91CD + [char]0x79BB + [char]0x7EBF + [char]0x52A0 + [char]0x8F7D); Blocker = $true }
        C3 = @{ Title = ("" + [char]0x793A + [char]0x4F8B + [char]0x9884 + [char]0x6807 + [char]0x6CE8 + [char]0x4E0E + [char]0x4FDD + [char]0x5B58); Blocker = $true }
        C4 = @{ Title = ("" + [char]0x8FDB + [char]0x7A0B + [char]0x4E0E + [char]0x4E34 + [char]0x65F6 + [char]0x76EE + [char]0x5F55 + [char]0x6E05 + [char]0x7406); Blocker = $true }
        C5 = @{ Title = ("" + [char]0x65F6 + [char]0x95F4 + [char]0x8BB0 + [char]0x5F55); Blocker = $false }
        D1 = @{ Title = ("" + [char]0x4E2D + [char]0x6587 + [char]0x002F + [char]0x7A7A + [char]0x683C + [char]0x5B89 + [char]0x88C5 + [char]0x8DEF + [char]0x5F84); Blocker = $true }
        D2 = @{ Title = ("" + [char]0x4E2D + [char]0x6587 + [char]0x002F + [char]0x7A7A + [char]0x683C + [char]0x56FE + [char]0x7247 + [char]0x76EE + [char]0x5F55); Blocker = $true }
        D3 = @{ Title = ("" + [char]0x53EA + [char]0x8BFB + [char]0x76EE + [char]0x5F55 + [char]0x56DE + [char]0x843D); Blocker = $true }
        D4 = @{ Title = ("" + [char]0x4E2D + [char]0x6587 + [char]0x540D + [char]0x0020 + [char]0x0057 + [char]0x0069 + [char]0x006E + [char]0x0064 + [char]0x006F + [char]0x0077 + [char]0x0073 + [char]0x0020 + [char]0x8D26 + [char]0x6237); Blocker = $true }
        D5 = @{ Title = ("" + [char]0x8D85 + [char]0x957F + [char]0x8DEF + [char]0x5F84); Blocker = $false }
        E1 = @{ Title = ("" + [char]0x88C5 + [char]0x57FA + [char]0x7EBF + [char]0x5E76 + [char]0x9020 + [char]0x6570 + [char]0x636E); Blocker = $true }
        E2 = @{ Title = ("" + [char]0x8986 + [char]0x76D6 + [char]0x5B89 + [char]0x88C5); Blocker = $true }
        E3 = @{ Title = ("" + [char]0x65E7 + [char]0x0020 + [char]0x005F + [char]0x0069 + [char]0x006E + [char]0x0074 + [char]0x0065 + [char]0x0072 + [char]0x006E + [char]0x0061 + [char]0x006C + [char]0x0020 + [char]0x6E05 + [char]0x7406); Blocker = $true }
        E4 = @{ Title = ("" + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F + [char]0x4E0D + [char]0x91CD + [char]0x590D); Blocker = $true }
        E5 = @{ Title = ("" + [char]0x5347 + [char]0x7EA7 + [char]0x4FDD + [char]0x7559 + [char]0x6570 + [char]0x636E); Blocker = $true }
        E6 = @{ Title = ("" + [char]0x7A0B + [char]0x5E8F + [char]0x8FD0 + [char]0x884C + [char]0x65F6 + [char]0x8986 + [char]0x76D6 + [char]0x5B89 + [char]0x88C5); Blocker = $false }
        F1 = @{ Title = ("" + [char]0x5378 + [char]0x8F7D + [char]0x5165 + [char]0x53E3 + [char]0x4E0E + [char]0x0020 + [char]0x0055 + [char]0x0041 + [char]0x0043); Blocker = $false }
        F2 = @{ Title = ("" + [char]0x5B89 + [char]0x88C5 + [char]0x76EE + [char]0x5F55 + [char]0x5220 + [char]0x9664); Blocker = $true }
        F3 = @{ Title = ("" + [char]0x5FEB + [char]0x6377 + [char]0x65B9 + [char]0x5F0F + [char]0x5220 + [char]0x9664); Blocker = $true }
        F4 = @{ Title = ("" + [char]0x5E94 + [char]0x7528 + [char]0x548C + [char]0x529F + [char]0x80FD + [char]0x6761 + [char]0x76EE + [char]0x5220 + [char]0x9664); Blocker = $true }
        F5 = @{ Title = ("" + [char]0x6807 + [char]0x6CE8 + [char]0x4E0E + [char]0x56DE + [char]0x843D + [char]0x6570 + [char]0x636E + [char]0x4FDD + [char]0x7559); Blocker = $true }
        F6 = @{ Title = ("" + [char]0x91CD + [char]0x88C5 + [char]0x540E + [char]0x6062 + [char]0x590D); Blocker = $true }
    }
    return $script:RowTable
}
function Get-MachineLabel {
    param([string]$Machine)
    if ($Machine -eq "win11") { return ("" + [char]0x0057 + [char]0x0069 + [char]0x006E + [char]0x0031 + [char]0x0031 + [char]0x0020 + [char]0x4E3B + [char]0x9A8C + [char]0x6536 + [char]0x673A) }
    if ($Machine -eq "win10") { return ("" + [char]0x0057 + [char]0x0069 + [char]0x006E + [char]0x0031 + [char]0x0030 + [char]0x0020 + [char]0x517C + [char]0x5BB9 + [char]0x673A) }
    return $Machine
}

function Get-RowSummary {
    param([string]$Id)
    $row = (Get-RowTable)[$Id]
    if ($null -eq $row) { return $Id }
    return ("{0} {1}" -f $Id, $row.Title)
}

function Get-StatusLabel {
    param([string]$Status)
    switch ($Status) {
        "pass" { return ("" + [char]0x901A + [char]0x8FC7) }
        "fail" { return ("" + [char]0x5931 + [char]0x8D25) }
        "skip" { return ("" + [char]0x672A + [char]0x6267 + [char]0x884C) }
        default { return ("" + [char]0x672A + [char]0x6267 + [char]0x884C) }
    }
}

function Get-AppName {
    # The install display name; also the shortcut name and the uninstall
    # DisplayName prefix the installer writes.
    return ("" + [char]0x0059 + [char]0x004F + [char]0x004C + [char]0x004F + [char]0x0020 + [char]0x6279 + [char]0x91CF + [char]0x9884 + [char]0x6807 + [char]0x6CE8 + [char]0x5DE5 + [char]0x5177)
}
