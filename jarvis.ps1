<#
.SYNOPSIS
Project J.A.R.V.I.S. — Master Windows 11 Desktop CLI & Launcher

.DESCRIPTION
Provides one-click management for starting the FastAPI daemon (port 8420),
launching the Next.js HUD (port 3000), configuring encrypted DPAPI secrets,
and running automated verification test suites.

.EXAMPLE
.\jarvis.ps1 start
.\jarvis.ps1 status
.\jarvis.ps1 test
.\jarvis.ps1 set-key GEMINI_API_KEY AIzaSy...
#>

param(
    [Parameter(Position=0)]
    [ValidateSet("start", "status", "test", "set-key", "tile", "stop", "mcps", "siri")]
    [string]$Action = "status",

    [Parameter(Position=1)]
    [string]$KeyName = "",

    [Parameter(Position=2)]
    [string]$KeyValue = ""
)

$ErrorActionPreference = "Stop"
$WorkspaceRoot = $PSScriptRoot

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "       PROJECT J.A.R.V.I.S. — WINDOWS 11 ORCHESTRATOR     " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

switch ($Action) {
    "start" {
        Write-Host "[1/2] Launching Orchestrator Daemon on http://127.0.0.1:8420..." -ForegroundColor Yellow
        $DaemonJob = Start-Process python -ArgumentList "-m uvicorn main:app --app-dir services/orchestrator-daemon --host 127.0.0.1 --port 8420 --reload" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized

        Start-Sleep -Seconds 2

        Write-Host "[2/2] Launching Next.js HUD Command Deck on http://localhost:3000..." -ForegroundColor Yellow
        $HudJob = Start-Process npm -ArgumentList "run dev --prefix apps/hud-frontend" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized

        Write-Host "`n✓ J.A.R.V.I.S. is online, sir." -ForegroundColor Green
        Write-Host "  • Daemon: http://127.0.0.1:8420 (WebSocket: ws://127.0.0.1:8420/ws/hud)" -ForegroundColor Gray
        Write-Host "  • HUD Deck: http://localhost:3000" -ForegroundColor Gray
        Write-Host "  • Press Alt+Space for Push-to-Talk or Win+J for Spotlight." -ForegroundColor Gray
    }

    "status" {
        Write-Host "Auditing J.A.R.V.I.S. Subsystems..." -ForegroundColor Yellow

        # Test Daemon port 8420
        $DaemonLive = Test-NetConnection -ComputerName 127.0.0.1 -Port 8420 -InformationLevel Quiet -WarningAction SilentlyContinue
        # Test HUD port 3000
        $HudLive = Test-NetConnection -ComputerName 127.0.0.1 -Port 3000 -InformationLevel Quiet -WarningAction SilentlyContinue

        Write-Host "  • Orchestrator Daemon (8420): " -NoNewline
        if ($DaemonLive) { Write-Host "ONLINE" -ForegroundColor Green } else { Write-Host "STOPPED" -ForegroundColor Red }

        Write-Host "  • HUD Command Deck (3000)   : " -NoNewline
        if ($HudLive) { Write-Host "ONLINE" -ForegroundColor Green } else { Write-Host "STOPPED" -ForegroundColor Red }

        # Check Active Window
        Write-Host "`nInspecting Active Foreground Window & Situational Telemetry..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); from telemetry.window_tracker import window_tracker; import json; print(json.dumps(window_tracker.get_active_window(), indent=2))"

        # Check DPAPI Credentials
        Write-Host "`nChecking Windows DPAPI Credential Vault..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); from security.keyring_bridge import keyring_bridge; import json; print(json.dumps(keyring_bridge.list_keys(), indent=2))"
    }

    "test" {
        Write-Host "Running 52+ test J.A.R.V.I.S. Verification Suite across all packages..." -ForegroundColor Yellow
        python -m pytest packages/hydrogen-router/tests packages/voice-pipeline/tests packages/mcp-servers/tests services/orchestrator-daemon/tests -v
        Write-Host "`nRunning Next.js TypeScript Check..." -ForegroundColor Yellow
        npm run typecheck --prefix apps/hud-frontend
    }

    "mcps" {
        Write-Host "Listing Connected Model Context Protocol (MCP) Client Pool..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); from mcp.client_pool import mcp_pool; import json; print(json.dumps(mcp_pool.list_servers(), indent=2))"
    }

    "siri" {
        Write-Host "Generating iOS Siri Shortcut Definition & HMAC Payload..." -ForegroundColor Yellow
        python scripts/generate_siri_shortcut.py
    }

    "set-key" {
        if (-not $KeyName -or -not $KeyValue) {
            Write-Host "Usage: .\jarvis.ps1 set-key <KEY_NAME> <KEY_VALUE>" -ForegroundColor Red
            return
        }
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); from security.keyring_bridge import keyring_bridge; keyring_bridge.set_secret('$KeyName', '$KeyValue'); print('✓ Encrypted $KeyName in Windows DPAPI Vault.')"
    }

    "tile" {
        Write-Host "Executing GlazeWM Deep Engineering Split (65% / 35%)..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); from integrations.glazewm import glazewm; import json; print(json.dumps(glazewm.tile_deep_engineering_split(), indent=2))"
    }

    "stop" {
        Write-Host "Terminating background J.A.R.V.I.S. services..." -ForegroundColor Yellow
        Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*services.orchestrator_daemon.main:app*" } | Stop-Process -Force
        Write-Host "✓ J.A.R.V.I.S. services halted." -ForegroundColor Green
    }
}
