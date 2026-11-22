<#
.SYNOPSIS
Project J.A.R.V.I.S. — Master Windows 11 Autonomous CLI & Launcher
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
$PidFile = Join-Path $WorkspaceRoot ".jarvis_daemon.pid"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "     PROJECT J.A.R.V.I.S. — AUTONOMOUS ORCHESTRATOR       " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

switch ($Action) {
    "launch" {
        $DaemonLive = Test-NetConnection -ComputerName 127.0.0.1 -Port 8420 -InformationLevel Quiet -WarningAction SilentlyContinue
        if (-not $DaemonLive) {
            Write-Host "[1/3] Starting Autonomous Orchestrator Daemon (:8420)..." -ForegroundColor Yellow
            $Proc = Start-Process python -ArgumentList "-m uvicorn main:app --app-dir services/orchestrator-daemon --host 127.0.0.1 --port 8420 --reload" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized
            $Proc.Id | Out-File -FilePath $PidFile -Encoding ascii -Force
            Start-Sleep -Seconds 2
        }

        $HudLive = Test-NetConnection -ComputerName 127.0.0.1 -Port 3000 -InformationLevel Quiet -WarningAction SilentlyContinue
        if (-not $HudLive) {
            Write-Host "[2/3] Starting HUD Server (:3000)..." -ForegroundColor Yellow
            Start-Process npm -ArgumentList "run dev --prefix apps/hud-frontend" -WorkingDirectory $WorkspaceRoot -WindowStyle Minimized
            Start-Sleep -Seconds 3
        }

        Write-Host "[3/3] Opening J.A.R.V.I.S. Command Deck Native Window..." -ForegroundColor Yellow
        $EdgePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
        if (Test-Path $EdgePath) {
            Start-Process $EdgePath -ArgumentList "--app=http://localhost:3000", "--window-size=1440,900"
        } else {
            Start-Process "http://localhost:3000"
        }
        Write-Host "`nJ.A.R.V.I.S. is live on your desktop, sir." -ForegroundColor Green
    }

    "shortcut" {
        & "$WorkspaceRoot\scripts\create_desktop_shortcut.ps1"
    }

    "start" {
        Write-Host "[1/2] Launching Autonomous Daemon on http://127.0.0.1:8420..." -ForegroundColor Yellow
        $DaemonJob = Start-Process python -ArgumentList "-m uvicorn main:app --app-dir services/orchestrator-daemon --host 127.0.0.1 --port 8420 --reload" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized
        $DaemonJob.Id | Out-File -FilePath $PidFile -Encoding ascii -Force
        Start-Sleep -Seconds 2

        Write-Host "[2/2] Launching Next.js HUD Command Deck on http://localhost:3000..." -ForegroundColor Yellow
        Start-Process npm -ArgumentList "run dev --prefix apps/hud-frontend" -WorkingDirectory $WorkspaceRoot -PassThru -WindowStyle Minimized | Out-Null

        Write-Host "`nJ.A.R.V.I.S. is online, sir." -ForegroundColor Green
        Write-Host "  - Daemon  : http://127.0.0.1:8420 (WS: ws://127.0.0.1:8420/ws/hud)" -ForegroundColor Gray
        Write-Host "  - HUD Deck: http://localhost:3000" -ForegroundColor Gray
    }

    "status" {
        Write-Host "Auditing J.A.R.V.I.S. Subsystems..." -ForegroundColor Yellow
        $DaemonLive = Test-NetConnection -ComputerName 127.0.0.1 -Port 8420 -InformationLevel Quiet -WarningAction SilentlyContinue
        $HudLive = Test-NetConnection -ComputerName 127.0.0.1 -Port 3000 -InformationLevel Quiet -WarningAction SilentlyContinue

        Write-Host "  - Orchestrator Daemon (8420): " -NoNewline
        if ($DaemonLive) { Write-Host "ONLINE" -ForegroundColor Green } else { Write-Host "STOPPED" -ForegroundColor Red }
        Write-Host "  - HUD Command Deck (3000)   : " -NoNewline
        if ($HudLive) { Write-Host "ONLINE" -ForegroundColor Green } else { Write-Host "STOPPED" -ForegroundColor Red }

        if ($DaemonLive) {
            $AutoStatus = Invoke-RestMethod -Uri "http://127.0.0.1:8420/api/v1/autonomy/status" -Method Get
            Write-Host ("  - Presence                  : " + $AutoStatus.presence.state) -ForegroundColor Cyan
            Write-Host ("  - Active Hooks              : " + $AutoStatus.hooks_enabled + " / " + $AutoStatus.hooks_total) -ForegroundColor Cyan
            Write-Host ("  - Hourly Tokens Used        : " + $AutoStatus.token_budget.hourly_tokens_used + " / " + $AutoStatus.token_budget.hourly_token_limit) -ForegroundColor Cyan
        }

        Write-Host "`nChecking Windows DPAPI Credential Vault..." -ForegroundColor Yellow
        python -c "import sys; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); from security.keyring_bridge import keyring_bridge; import json; print(json.dumps(keyring_bridge.list_keys(), indent=2))"
    }

    "test" {
        Write-Host "Running J.A.R.V.I.S. Full Automated Verification Suite..." -ForegroundColor Yellow
        python -m pytest packages/hydrogen-router/tests packages/voice-pipeline/tests packages/mcp-servers/tests services/orchestrator-daemon/tests -v
        Write-Host "`nRunning Next.js TypeScript Check..." -ForegroundColor Yellow
        npm run typecheck --prefix apps/hud-frontend
    }

    "mcps" {
        python -c "import sys; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); sys.path.insert(0, 'packages/mcp-servers'); from mcp.client_pool import mcp_pool; import json; print(json.dumps(mcp_pool.list_servers(), indent=2))"
    }

    "siri" {
        python scripts/generate_siri_shortcut.py
    }

    "set-key" {
        if (-not $KeyName -or -not $KeyValue) {
            Write-Host "Usage: .\jarvis.ps1 set-key <KEY_NAME> <KEY_VALUE>" -ForegroundColor Red
            return
        }
        python -c "import sys; sys.path.insert(0, 'services/orchestrator-daemon'); sys.path.insert(0, 'packages/contracts/python'); from security.keyring_bridge import keyring_bridge; keyring_bridge.set_secret('$KeyName', '$KeyValue'); print('Encrypted $KeyName in Windows DPAPI Vault.')"
    }

    "tile" {
        python -c "import sys; sys.path.insert(0, 'services/orchestrator-daemon'); from integrations.glazewm import glazewm; import json; print(json.dumps(glazewm.tile_deep_engineering_split(), indent=2))"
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
        $Reason = if ($KeyName) { $KeyName } else { "Diagnostic voice check from J.A.R.V.I.S. autonomous daemon." }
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
        Write-Host "Terminating background J.A.R.V.I.S. services..." -ForegroundColor Yellow
        if (Test-Path $PidFile) {
            $SavedPid = Get-Content $PidFile -ErrorAction SilentlyContinue
            if ($SavedPid) {
                Stop-Process -Id $SavedPid -Force -ErrorAction SilentlyContinue
            }
            Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
        }
        Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -like "*uvicorn*8420*" -or $_.CommandLine -like "*orchestrator-daemon*" } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Write-Host "J.A.R.V.I.S. services halted." -ForegroundColor Green
    }
}
