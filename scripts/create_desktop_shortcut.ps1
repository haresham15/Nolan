# Project J.A.R.V.I.S. / N.O.L.A.N. — Windows 11 Desktop Shortcut Generator
# Creates a 1-click zero-flicker desktop shortcut that boots the daemon & HUD
# completely silent and hidden under the frontend veil.

$ErrorActionPreference = "Stop"
$ScriptRoot = Split-Path -Parent $PSScriptRoot
$DesktopFolder = [Environment]::GetFolderPath("Desktop")
$IconPath = Join-Path $ScriptRoot "apps\desktop-shell\src-tauri\icons\icon.ico"
$VbsLauncher = Join-Path $ScriptRoot "scripts\launch_silent.vbs"
$WscriptExe = "C:\Windows\System32\wscript.exe"

if (-not (Test-Path $WscriptExe)) {
    $WscriptExe = (Get-Command wscript.exe -ErrorAction SilentlyContinue).Source
}

Write-Host "Creating 1-Click Zero-Flicker Desktop Shortcuts..." -ForegroundColor Cyan

$WshShell = New-Object -ComObject WScript.Shell

# Shortcut names to ensure 1-click availability
$ShortcutNames = @("Project J.A.R.V.I.S..lnk", "Project N.O.L.A.N..lnk")

foreach ($name in $ShortcutNames) {
    $shortcutPath = Join-Path $DesktopFolder $name
    $shortcut = $WshShell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $WscriptExe
    $shortcut.Arguments = "`"$VbsLauncher`""
    $shortcut.WorkingDirectory = $ScriptRoot
    $shortcut.Description = "Project J.A.R.V.I.S. / N.O.L.A.N. — 1-Click Desktop Orchestrator"
    $shortcut.WindowStyle = 7 # Minimized/Hidden
    if (Test-Path $IconPath) {
        $shortcut.IconLocation = "$IconPath, 0"
    }
    $shortcut.Save()
    Write-Host "  ✓ Created/Updated: $shortcutPath" -ForegroundColor Green
}

# Also place in Start Menu Programs for instant Windows Search / Start Menu pinning
$StartMenuPrograms = [Environment]::GetFolderPath("Programs")
if (Test-Path $StartMenuPrograms) {
    $startShortcutPath = Join-Path $StartMenuPrograms "Project N.O.L.A.N..lnk"
    $startShortcut = $WshShell.CreateShortcut($startShortcutPath)
    $startShortcut.TargetPath = $WscriptExe
    $startShortcut.Arguments = "`"$VbsLauncher`""
    $startShortcut.WorkingDirectory = $ScriptRoot
    $startShortcut.Description = "Project N.O.L.A.N. — 1-Click Desktop Orchestrator"
    $startShortcut.WindowStyle = 7
    if (Test-Path $IconPath) {
        $startShortcut.IconLocation = "$IconPath, 0"
    }
    $startShortcut.Save()
    Write-Host "  ✓ Registered in Windows Start Menu: $startShortcutPath" -ForegroundColor Green
}

Write-Host "`n✓ 1-Click Zero-Flicker shortcuts are ready on your desktop, Nunu." -ForegroundColor Cyan
Write-Host "  Target: $WscriptExe `"$VbsLauncher`"" -ForegroundColor Gray
Write-Host "  Behavior: Boots backend daemon (:8420) & HUD (:3000) completely hidden with ZERO console flicker." -ForegroundColor Gray
