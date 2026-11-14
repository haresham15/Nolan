# Project J.A.R.V.I.S. — Windows 11 Desktop Shortcut Generator
# Creates a 1-click desktop shortcut on Windows to launch J.A.R.V.I.S. instantly.

$ErrorActionPreference = "Stop"
$ScriptRoot = Split-Path -Parent $PSScriptRoot
$DesktopFolder = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopFolder "Project J.A.R.V.I.S..lnk"
$IconPath = Join-Path $ScriptRoot "apps\desktop-shell\src-tauri\icons\icon.ico"
$LauncherScript = Join-Path $ScriptRoot "jarvis.ps1"

Write-Host "Creating Windows Desktop Shortcut for J.A.R.V.I.S...." -ForegroundColor Cyan

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "powershell.exe"
$Shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Minimized -File `"$LauncherScript`" launch"
$Shortcut.WorkingDirectory = $ScriptRoot
$Shortcut.Description = "Project J.A.R.V.I.S. — Personal Desktop AI Orchestrator & Smart Home Hub"
if (Test-Path $IconPath) {
    $Shortcut.IconLocation = "$IconPath, 0"
}
$Shortcut.Save()

Write-Host "✓ Desktop Shortcut created successfully:" -ForegroundColor Green
Write-Host "  Location: $ShortcutPath" -ForegroundColor Gray
Write-Host "  Target: $LauncherScript launch" -ForegroundColor Gray
