#requires -Version 5.1
<#
.SYNOPSIS
    Shared helpers for the A-C acceptance tool (ticket #35).

.DESCRIPTION
    Written for PowerShell 5.1 as shipped on a stock Windows 10/11: no Test-Json,
    no Set-Content -Encoding UTF8BOM surprises, and every file write is an
    explicit UTF-8 write so the report renders the same everywhere.

    The one rule this file enforces for the rest of the tool: state is JSON,
    facts are JSON, and both are read back the same way they were written. A
    result table that cannot be replayed is not evidence.
#>

Set-StrictMode -Version Latest

$script:ToolRoot = $PSScriptRoot
$script:RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

# --- encodings -------------------------------------------------------------

function Write-JsonFile {
    param([string]$Path, $Object)
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    $json = $Object | ConvertTo-Json -Depth 16
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $json, $utf8)
}

function Read-JsonFile {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    $text = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    if (-not $text.Trim()) { return $null }
    return ($text | ConvertFrom-Json)
}

function Resolve-ToolPath {
    param([string]$Path)
    if (-not $Path) { return "" }
    if ([System.IO.Path]::IsPathRooted($Path)) { return [System.IO.Path]::GetFullPath($Path) }
    return [System.IO.Path]::GetFullPath((Join-Path (Get-Location).Path $Path))
}

function Get-ToolDataDir {
    <#
        Where machine state and facts live. Defaults to LOCALAPPDATA so the
        acceptance run survives a repo re-checkout; -DataDir overrides it.
    #>
    if ($env:LOCALAPPDATA) {
        return (Join-Path $env:LOCALAPPDATA "yolo-annotator-acceptance")
    }
    return (Join-Path ([System.IO.Path]::GetTempPath()) "yolo-annotator-acceptance")
}

# --- evidence --------------------------------------------------------------
# One facts file per run, appended record by record, so a crash halfway through
# still leaves what it already proved. Same shape as the Python probe writes:
#   {"schema":1,"records":[{"check":"C2","key":"weights","value":...,"at":"..."}]}

$script:FactsSchema = 1

function Get-FactsPath {
    param([string]$DataDir)
    if (-not $DataDir) { $DataDir = Get-ToolDataDir }
    return (Join-Path $DataDir "facts.json")
}

function Add-Fact {
    param([string]$Path, [string]$Check, [string]$Key, $Value = "")
    $records = New-Object System.Collections.Generic.List[object]
    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        $existing = Read-JsonFile $Path
        if ($null -ne $existing -and $null -ne $existing.records) {
            foreach ($record in @($existing.records)) { $records.Add($record) | Out-Null }
        }
    }
    $records.Add([pscustomobject]@{
            check = $Check
            key   = $Key
            value = $Value
            at    = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
        }) | Out-Null
    Write-JsonFile -Path $Path -Object ([pscustomobject]@{ schema = $script:FactsSchema; records = $records.ToArray() })
}

function Get-Facts {
    param([string]$Path)
    $data = Read-JsonFile $Path
    if ($null -eq $data) { return @() }
    if ($null -ne $data.PSObject.Properties["schema"] -and $data.schema -ne $script:FactsSchema) {
        throw ("Facts file has an unknown schema (" + $data.schema + "): " + $Path)
    }
    return @($data.records)
}

function Get-FactValue {
    param([string]$Path, [string]$Check, [string]$Key)
    $hits = @(Get-Facts $Path | Where-Object { $_.check -eq $Check -and $_.key -eq $Key })
    if ($hits.Count -eq 0) { return $null }
    return $hits[$hits.Count - 1].value
}

# --- state -----------------------------------------------------------------

function Get-StatePath {
    param([string]$DataDir)
    if (-not $DataDir) { $DataDir = Get-ToolDataDir }
    return (Join-Path $DataDir "state.json")
}

function New-ToolState {
    param([string]$Machine)
    $now = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $values = [ordered]@{}
    foreach ($id in @((Get-RowTable).Keys)) { $values[$id] = @{} }
    return [pscustomobject]@{
        schema    = 1
        machine   = $Machine
        created   = $now
        updated   = $now
        setupPath = ""
        notesPath = ""
        install   = @{}
        values    = [pscustomobject]$values
        notes     = @()
    }
}

function Get-ToolState {
    param([string]$Path)
    return (Read-JsonFile $Path)
}

function Save-ToolState {
    param([string]$Path, $State)
    $State.updated = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    Write-JsonFile -Path $Path -Object $State
}

function Set-StateValue {
    param([string]$Path, [string]$Check, [string]$Key, $Value)
    $state = Get-ToolState $Path
    if ($null -eq $state) { throw ("No acceptance state at " + $Path) }
    $bucket = $state.values.$Check
    if ($null -eq $bucket) { throw ("Unknown acceptance row: " + $Check) }
    $bucket | Add-Member -NotePropertyName $Key -NotePropertyValue $Value -Force
    Save-ToolState -Path $Path -State $state
}

function Get-StateValue {
    param($State, [string]$Check, [string]$Key)
    if ($null -eq $State) { return $null }
    $bucket = $State.values.$Check
    if ($null -eq $bucket) { return $null }
    $property = $bucket.PSObject.Properties[$Key]
    if ($null -eq $property) { return $null }
    return $property.Value
}

function Add-StateNote {
    param([string]$Path, [string]$Check, [string]$Text)
    $state = Get-ToolState $Path
    if ($null -eq $state) { throw ("No acceptance state at " + $Path) }
    $list = New-Object System.Collections.Generic.List[string]
    foreach ($note in @($state.notes)) { $list.Add([string]$note) | Out-Null }
    $list.Add(("[" + $Check + "] " + $Text)) | Out-Null
    $state.notes = $list.ToArray()
    Save-ToolState -Path $Path -State $state
}

# --- misc ------------------------------------------------------------------

function Format-Megabytes {
    param([long]$Bytes)
    return [math]::Round($Bytes / 1000000, 1)
}

function Test-InteractiveDesktop {
    return [Environment]::UserInteractive
}

function Get-CurrentIdentityIsAdmin {
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        return (New-Object Security.Principal.WindowsPrincipal($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch {
        return $false
    }
}
