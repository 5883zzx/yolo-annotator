#requires -Version 5.1
<#
.SYNOPSIS
    Window helpers for the A-C acceptance tool, driven by UI Automation.

.DESCRIPTION
    The checklist asks a person to double-click a shortcut and press the
    installer's buttons. This file is that person for the mechanical parts: it
    finds a window by process or title, waits for it instead of sleeping, and
    presses buttons by their visible name.

    Nothing here clicks pixel coordinates. An Inno wizard page whose layout
    depends on the installed language is exactly the thing the checklist
    exists to catch; driving it by position would hide a layout problem instead
    of failing on it.

    Everything degrades to $false or [IntPtr]::Zero rather than throwing: a
    window that never appeared is an acceptance failure the caller records.
#>

Set-StrictMode -Version Latest

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms

if (-not ("AcceptanceNative" -as [type])) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class AcceptanceNative {
    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool IsWindowVisible(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);

    [DllImport("user32.dll")]
    public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);

    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    public static IntPtr FindTopWindow(uint pid) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr hWnd, IntPtr lParam) {
            uint owner;
            GetWindowThreadProcessId(hWnd, out owner);
            if (owner == pid && IsWindowVisible(hWnd)) { found = hWnd; return false; }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@ -ErrorAction SilentlyContinue
}

function Wait-WindowForProcess {
    <#
        Wait for a visible top-level window owned by -ProcessId. Returns the
        hwnd, or [IntPtr]::Zero after -TimeoutSeconds.
    #>
    param([int]$ProcessId, [int]$TimeoutSeconds = 90)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $proc = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
        if ($null -eq $proc) { return [IntPtr]::Zero }
        if ($proc.MainWindowHandle -ne [IntPtr]::Zero) { return $proc.MainWindowHandle }
        $hwnd = [AcceptanceNative]::FindTopWindow([uint32]$ProcessId)
        if ($hwnd -ne [IntPtr]::Zero) { return $hwnd }
        Start-Sleep -Milliseconds 200
    }
    return [IntPtr]::Zero
}

function Get-UiButton {
    <#
        Find an enabled button whose visible name matches one of -Names
        (regex, tried in order). $null when nothing matches now.
    #>
    param([IntPtr]$Hwnd, [string[]]$Names)
    if ($Hwnd -eq [IntPtr]::Zero) { return $null }
    try {
        $root = [System.Windows.Automation.AutomationElement]::FromHandle($Hwnd)
    } catch {
        return $null
    }
    if ($null -eq $root) { return $null }
    $condition = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::Button
    )
    $buttons = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condition)
    foreach ($name in $Names) {
        foreach ($button in $buttons) {
            $label = $button.Current.Name
            if ($label -match $name) {
                if ($button.GetCurrentPropertyValue([System.Windows.Automation.AutomationElement]::IsEnabledProperty)) {
                    return $button
                }
            }
        }
    }
    return $null
}

function Invoke-UiButton {
    param($Button)
    if ($null -eq $Button) { return $false }
    $pattern = $null
    if ($Button.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) {
        ([System.Windows.Automation.InvokePattern]$pattern).Invoke()
        return $true
    }
    try {
        $Button.SetFocus()
        [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
        return $true
    } catch {
        return $false
    }
}

function Press-UiButton {
    param([IntPtr]$Hwnd, [string[]]$Names, [int]$TimeoutSeconds = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $button = Get-UiButton -Hwnd $Hwnd -Names $Names
        if ($null -ne $button) { return (Invoke-UiButton -Button $button) }
        Start-Sleep -Milliseconds 300
    } while ((Get-Date) -lt $deadline)
    return $false
}

function Close-AppWindow {
    <#
        Ask the app window to close the way a person would and wait for the
        process to exit. CloseMainWindow posts WM_CLOSE to the window itself, so
        it does not depend on which window happens to have keyboard focus -
        SendKeys only reaches the foreground window, which on a machine someone
        is using is often not this one.
    #>
    param([System.Diagnostics.Process]$Process, [int]$TimeoutSeconds = 20)
    if ($null -eq $Process) { return $false }
    if ($Process.HasExited) { return $true }
    $null = Wait-WindowForProcess -ProcessId $Process.Id -TimeoutSeconds 10
    $Process.Refresh()
    $posted = $false
    try { $posted = $Process.CloseMainWindow() } catch { $posted = $false }
    if (-not $posted) {
        $hwnd = Wait-WindowForProcess -ProcessId $Process.Id -TimeoutSeconds 2
        if ($hwnd -eq [IntPtr]::Zero) { return $false }
    }
    return $Process.WaitForExit($TimeoutSeconds * 1000)
}

function Get-ShortcutFile {
    <#
        Locate a shortcut by name in one of the two places the checklist names:
        the desktop, or the start menu (which the installer fills flat).
    #>
    param([string]$Name, [ValidateSet("desktop", "start")][string]$Scope)
    $dirs = @()
    if ($Scope -eq "desktop") {
        $dirs += [Environment]::GetFolderPath("Desktop")
    } else {
        $dirs += [Environment]::GetFolderPath("Programs")
        $dirs += [Environment]::GetFolderPath("CommonPrograms")
    }
    foreach ($dir in $dirs) {
        if (-not $dir -or -not (Test-Path -LiteralPath $dir)) { continue }
        $hit = @(Get-ChildItem -LiteralPath $dir -Filter "*.lnk" -File -ErrorAction SilentlyContinue |
            Where-Object { $_.BaseName -eq $Name } | Select-Object -First 1)
        if ($hit.Count -gt 0) { return $hit[0].FullName }
    }
    return ""
}

function Get-ShortcutTarget {
    param([string]$Path)
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) {
        return [pscustomobject]@{ TargetPath = ""; WorkingDirectory = "" }
    }
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($Path)
    return [pscustomobject]@{
        TargetPath       = [string]$shortcut.TargetPath
        WorkingDirectory = [string]$shortcut.WorkingDirectory
    }
}