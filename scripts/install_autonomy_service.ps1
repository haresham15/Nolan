<#
.SYNOPSIS
Installs or removes Project N.O.L.A.N. as an auto-starting, crash-recovering Windows 11 Scheduled Task
plus optional Cloudflare Tunnel / Tailscale Funnel sidecar for 24/7 autonomous operation.
#>
param(
    [ValidateSet("install", "uninstall")]
    [string]$Mode = "install",

    [ValidateSet("none", "cloudflared", "tailscale")]
    [string]$Tunnel = "cloudflared",

    [string]$CloudflareTunnelName = "nolan"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..").Path
$LogDir = Join-Path $RepoRoot "logs"
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }

$DaemonTaskName = "ProjectNolanDaemon"
$TunnelTaskName = "ProjectNolanTunnel"
$LegacyDaemonTask = "ProjectJarvisDaemon"
$LegacyTunnelTask = "ProjectJarvisTunnel"

if ($Mode -eq "uninstall") {
    Unregister-ScheduledTask -TaskName $DaemonTaskName -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $TunnelTaskName -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $LegacyDaemonTask -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $LegacyTunnelTask -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed N.O.L.A.N. autonomous scheduled tasks." -ForegroundColor Yellow
    return
}

$PythonExe = (Get-Command python).Source
$DaemonArgs = "-m uvicorn main:app --app-dir `"$RepoRoot\services\orchestrator-daemon`" --host 127.0.0.1 --port 8420"

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument $DaemonArgs -WorkingDirectory $RepoRoot
$Trigger = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask -TaskName $DaemonTaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Project N.O.L.A.N. 24/7 Autonomous FastAPI Orchestrator Daemon (:8420)" -Force | Out-Null
Write-Host "Registered Windows auto-start service: $DaemonTaskName" -ForegroundColor Green

if ($Tunnel -eq "cloudflared") {
    $CfCmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($CfCmd) {
        $TAction = New-ScheduledTaskAction -Execute $CfCmd.Source -Argument "tunnel run $CloudflareTunnelName" -WorkingDirectory $RepoRoot
        Register-ScheduledTask -TaskName $TunnelTaskName -Action $TAction -Trigger $Trigger -Settings $Settings -Description "Project N.O.L.A.N. Cloudflare Tunnel Ingress" -Force | Out-Null
        Write-Host "Registered Cloudflare Tunnel task: $TunnelTaskName (tunnel=$CloudflareTunnelName)" -ForegroundColor Green
    } else {
        Write-Host "cloudflared not found on PATH. Install via: winget install Cloudflare.cloudflared" -ForegroundColor Yellow
    }
} elseif ($Tunnel -eq "tailscale") {
    $TsCmd = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($TsCmd) {
        $TAction = New-ScheduledTaskAction -Execute $TsCmd.Source -Argument "funnel 8420" -WorkingDirectory $RepoRoot
        Register-ScheduledTask -TaskName $TunnelTaskName -Action $TAction -Trigger $Trigger -Settings $Settings -Description "Project N.O.L.A.N. Tailscale Funnel Ingress" -Force | Out-Null
        Write-Host "Registered Tailscale Funnel task: $TunnelTaskName (port 8420)" -ForegroundColor Green
    } else {
        Write-Host "tailscale CLI not found on PATH." -ForegroundColor Yellow
    }
}
