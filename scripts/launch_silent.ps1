# Project J.A.R.V.I.S. / N.O.L.A.N. — Zero-Flicker Silent Desktop Launcher
# Boots daemon (:8420) and frontend HUD (:3000) completely hidden under the veil.
# Zero console windows or taskbar noise. The sole visible UI is the Edge Native App frame.

$ErrorActionPreference = "SilentlyContinue"
$ScriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
$WorkspaceRoot = Split-Path -Parent $ScriptDir
$LogFile = Join-Path $WorkspaceRoot "scripts\launcher.log"
$DaemonPidFile = Join-Path $WorkspaceRoot ".jarvis_daemon.pid"
$HudPidFile = Join-Path $WorkspaceRoot ".hud_frontend.pid"

function Log-Message([string]$msg) {
    $timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    "[$timestamp] $msg" | Out-File -FilePath $LogFile -Append -Encoding utf8
}

function Test-PortQuick([int]$portNumber, [int]$timeoutMs = 400) {
    try {
        $socket = New-Object System.Net.Sockets.Socket([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
        $endpoint = New-Object System.Net.IPEndPoint([System.Net.IPAddress]::Loopback, $portNumber)
        $iar = $socket.BeginConnect($endpoint, $null, $null)
        $connected = $iar.AsyncWaitHandle.WaitOne($timeoutMs, $false)
        if ($connected -and $socket.Connected) {
            $socket.EndConnect($iar)
            $socket.Close()
            return $true
        }
        $socket.Close()
        return $false
    } catch {
        return $false
    }
}

Log-Message "=== One-Click Desktop Launch Sequence Initiated ==="

# 1. Resolve Python binary
$PythonPath = "python.exe"
$resolvedPython = (Get-Command python -ErrorAction SilentlyContinue).Source
if ($resolvedPython) {
    $PythonPath = $resolvedPython
}

# 2. Check and start Orchestrator Daemon (:8420)
$isDaemonLive = Test-PortQuick 8420
if (-not $isDaemonLive) {
    Log-Message "Starting FastAPI Orchestrator Daemon on port 8420..."
    $daemonProc = Start-Process $PythonPath -ArgumentList "-m uvicorn main:app --app-dir services/orchestrator-daemon --host 127.0.0.1 --port 8420" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Hidden
    if ($daemonProc) {
        $daemonProc.Id | Out-File -FilePath $DaemonPidFile -Encoding ascii -Force
        Log-Message "Daemon started with PID $($daemonProc.Id)"
    }
} else {
    Log-Message "Orchestrator Daemon is already running on port 8420."
}

# 3. Check and start Next.js HUD Frontend (:3000)
$isHudLive = Test-PortQuick 3000
if (-not $isHudLive) {
    Log-Message "Starting Next.js HUD Frontend on port 3000..."
    $hudDir = Join-Path $WorkspaceRoot "apps\hud-frontend"
    $hudProc = Start-Process "cmd.exe" -ArgumentList "/c npm.cmd run dev" -WorkingDirectory $hudDir -PassThru -WindowStyle Hidden
    if ($hudProc) {
        $hudProc.Id | Out-File -FilePath $HudPidFile -Encoding ascii -Force
        Log-Message "HUD Frontend started with PID $($hudProc.Id)"
    }
} else {
    Log-Message "HUD Frontend is already running on port 3000."
}

# 4. Wait for services to be ready
$maxWaitSec = 20
$waited = 0
while ($waited -lt $maxWaitSec) {
    $daemonReady = Test-PortQuick 8420
    $hudReady = Test-PortQuick 3000
    if ($daemonReady -and $hudReady) {
        Log-Message "Both daemon (:8420) and HUD (:3000) are responsive after ${waited}s."
        break
    }
    Start-Sleep -Milliseconds 500
    $waited += 0.5
}

# 5. Bring up the frontend veil in native desktop app window
$EdgePaths = @(
    "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
)

$AppOpened = $false
foreach ($edge in $EdgePaths) {
    if (Test-Path $edge) {
        Log-Message "Launching Edge Native App Mode Window ($edge)..."
        Start-Process $edge -ArgumentList "--app=http://localhost:3000", "--window-size=1440,900"
        $AppOpened = $true
        break
    }
}

if (-not $AppOpened) {
    Log-Message "Edge executable not found, opening default browser to http://localhost:3000..."
    Start-Process "http://localhost:3000"
}

Log-Message "=== Launch Sequence Completed. App is active. ==="
