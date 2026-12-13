<#
.SYNOPSIS
Project N.O.L.A.N. — Nunu's Orchestrated Local Agent Network
Master Windows 11 Desktop CLI & Launcher

.DESCRIPTION
Provides one-click management for starting the FastAPI daemon (port 8420),
launching the Next.js HUD (port 3000), configuring encrypted DPAPI secrets,
and running automated verification test suites.

.EXAMPLE
.\nolan.ps1 start
.\nolan.ps1 status
.\nolan.ps1 test
.\nolan.ps1 set-key GEMINI_API_KEY AIzaSy...
#>

param(
    [Parameter(Position=0)]
    [ValidateSet("start", "status", "test", "set-key", "tile", "stop", "mcps", "siri", "launch", "shortcut", "install-service", "uninstall-service", "tunnel", "call-test", "hooks", "budget")]
    [string]$Action = "status",

    [Parameter(Position=1)]
    [string]$KeyName = "",

    [Parameter(Position=2)]
    [string]$KeyValue = ""
)

$ErrorActionPreference = "Stop"
$WorkspaceRoot = $PSScriptRoot
$PidFile = Join-Path $WorkspaceRoot ".nolan_daemon.pid"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   PROJECT N.O.L.A.N. — NUNU'S ORCHESTRATED AGENT NETWORK  " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

switch ($Action) {
    "launch" {
        Write-Host "Launching N.O.L.A.N. under the frontend veil (Zero Console Flicker)..." -ForegroundColor Cyan
        & "$WorkspaceRoot\scripts\launch_silent.ps1"
        Write-Host "`n✓ Nolan is live on your desktop, Nunu." -ForegroundColor Green
    }

    "shortcut" {
        & "$WorkspaceRoot\scripts\create_desktop_shortcut.ps1"
    }

    "start" {
        Write-Host "[1/2] Launching Orchestrator Daemon on http://127.0.0.1:8420..." -ForegroundColor Yellow
        $DaemonJob = Start-Process python -ArgumentList "-m uvicorn main:app --app-dir services/orchestrator-daemon --host 127.0.0.1 --port 8420 --reload" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized
        $DaemonJob.Id | Out-File -FilePath $PidFile -Encoding ascii -Force

        Start-Sleep -Seconds 2

        Write-Host "[2/2] Launching Next.js HUD Command Deck on http://localhost:3000..." -ForegroundColor Yellow
        $HudJob = Start-Process npm -ArgumentList "run dev --prefix apps/hud-frontend" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized

        Write-Host "`n✓ Nolan is online, Nunu." -ForegroundColor Green
        Write-Host "  • Daemon: http://127.0.0.1:8420 (WebSocket: ws://127.0.0.1:8420/ws/hud)" -ForegroundColor Gray
        Write-Host "  • HUD Deck: http://localhost:3000" -ForegroundColor Gray
        Write-Host "  • Press Alt+Space for Push-to-Talk or Win+J for Spotlight." -ForegroundColor Gray
    }

    "status" {
        Write-Host "Auditing N.O.L.A.N. Subsystems..." -ForegroundColor Yellow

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

        # Check Voice & STT Engine
        Write-Host "`nSpeech-to-Text & Voice Engine (Wispr Flow / Faster-Whisper)..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); sys.path.insert(0, 'packages/voice-pipeline'); from voice_pipeline import stt_engine; from security.keyring_bridge import keyring_bridge; import json; print(json.dumps({'active_stt_engine': stt_engine.active_engine.value, 'wispr_flow_key_set': bool(keyring_bridge.get_secret('WISPR_FLOW_API_KEY'))}, indent=2))"
    }

    "test" {
        Write-Host "Running 85-test N.O.L.A.N. Verification Suite across all packages..." -ForegroundColor Yellow
        python -m pytest packages/ services/ -v
        Write-Host "`nRunning Next.js TypeScript Check..." -ForegroundColor Yellow
        npx tsc -p apps/hud-frontend/tsconfig.json --noEmit
    }

    "mcps" {
        Write-Host "Listing Connected Model Context Protocol (MCP) Client Pool..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); sys.path.insert(0, 'packages/mcp-servers'); from mcp.client_pool import mcp_pool; import json; print(json.dumps(mcp_pool.list_servers(), indent=2))"
    }

    "siri" {
        Write-Host "Generating iOS Siri Shortcut Definition & HMAC Payload..." -ForegroundColor Yellow
        python scripts/generate_siri_shortcut.py
    }

    "set-key" {
        if (-not $KeyName -or -not $KeyValue) {
            Write-Host "Usage: .\nolan.ps1 set-key <KEY_NAME> <KEY_VALUE>" -ForegroundColor Red
            return
        }
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); from security.keyring_bridge import keyring_bridge; keyring_bridge.set_secret('$KeyName', '$KeyValue'); print('✓ Encrypted $KeyName in Windows DPAPI Vault.')"
    }

    "tile" {
        Write-Host "Executing GlazeWM Deep Engineering Split (65% / 35%)..." -ForegroundColor Yellow
        python -c "import sys; from pathlib import Path; sys.path.insert(0, 'services/orchestrator-daemon'); from integrations.glazewm import glazewm; import json; print(json.dumps(glazewm.tile_deep_engineering_split(), indent=2))"
    }

    "install-service" {
        $TunnelChoice = if ($KeyName) { $KeyName } else { "cloudflared" }
        & "$WorkspaceRoot\scripts\install_autonomy_service.ps1" -Mode install -Tunnel $TunnelChoice
    }

    "uninstall-service" {
        & "$WorkspaceRoot\scripts\install_autonomy_service.ps1" -Mode uninstall
    }

    "tunnel" {
        $Provider = if ($KeyName) { $KeyName } else { "cloudflared" }
        if ($Provider -eq "tailscale") {
            Write-Host "Starting Tailscale Funnel on port 8420..." -ForegroundColor Yellow
            tailscale funnel 8420
        } else {
            Write-Host "Starting Cloudflare Tunnel to http://127.0.0.1:8420..." -ForegroundColor Yellow
            cloudflared tunnel --url http://127.0.0.1:8420
        }
    }

    "call-test" {
        $Reason = if ($KeyName) { $KeyName } else { "Diagnostic voice check from N.O.L.A.N. autonomous daemon." }
        $Body = @{ reason = $Reason; bypass_budget = $true } | ConvertTo-Json
        $Res = Invoke-RestMethod -Uri "http://127.0.0.1:8420/api/v1/voice/call" -Method Post -ContentType "application/json" -Body $Body
        $Res | ConvertTo-Json -Depth 5
    }

    "hooks" {
        $Res = Invoke-RestMethod -Uri "http://127.0.0.1:8420/api/v1/hooks" -Method Get
        $Res.hooks | Select-Object id, name, enabled, trigger_type, severity, cooldown_sec | Format-Table -AutoSize
    }

    "budget" {
        $Res = Invoke-RestMethod -Uri "http://127.0.0.1:8420/api/v1/hydrogen/budget" -Method Get
        $Res | ConvertTo-Json -Depth 5
    }

    "stop" {
        Write-Host "Terminating background N.O.L.A.N. services..." -ForegroundColor Yellow
        $DaemonPidFile = Join-Path $WorkspaceRoot ".jarvis_daemon.pid"
        $HudPidFile = Join-Path $WorkspaceRoot ".hud_frontend.pid"
        if (Test-Path $PidFile) {
            $SavedPid = Get-Content $PidFile -ErrorAction SilentlyContinue
            if ($SavedPid) { Stop-Process -Id $SavedPid -Force -ErrorAction SilentlyContinue }
            Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path $DaemonPidFile) {
            $SavedDaemon = Get-Content $DaemonPidFile -ErrorAction SilentlyContinue
            if ($SavedDaemon) { Stop-Process -Id $SavedDaemon -Force -ErrorAction SilentlyContinue }
            Remove-Item $DaemonPidFile -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path $HudPidFile) {
            $SavedHud = Get-Content $HudPidFile -ErrorAction SilentlyContinue
            if ($SavedHud) { Stop-Process -Id $SavedHud -Force -ErrorAction SilentlyContinue }
            Remove-Item $HudPidFile -Force -ErrorAction SilentlyContinue
        }
        Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -like "*uvicorn*8420*" -or $_.CommandLine -like "*orchestrator-daemon*" } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -like "*next*dev*" -or $_.CommandLine -like "*hud-frontend*" } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Write-Host "✓ All Nolan services halted." -ForegroundColor Green
    }
}
