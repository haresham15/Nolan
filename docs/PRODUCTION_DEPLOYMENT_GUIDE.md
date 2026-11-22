# Project N.O.L.A.N. — Production Deployment Guide for Windows 11
**Nunu's Orchestrated Local Agent Network**

This operational manual documents how to configure, deploy, and maintain Project N.O.L.A.N. as a permanent, crash-resilient 24/7 background production application on Windows 11.

---

## 1. Production Architecture Topology

```text
                                  +-------------------------------------------------------------+
                                  |                 Windows 11 User Session                     |
                                  |                                                             |
                                  |   +-----------------------+     +-----------------------+   |
                                  |   | Project N.O.L.A.N.    |     | Edge App Mode / Tauri |   |
                                  |   | Desktop Shortcut      | --> | Native Frameless HUD  |   |
                                  |   | (Win+J / Alt+Space)   |     | (http://localhost:3000|   |
                                  |   +-----------------------+     +-----------+-----------+   |
                                  +---------------------------------------------|---------------+
                                                                                | WebSocket / REST
                                                                                v
+-------------------------------------------------------------------------------------------------------------------------------+
|                                    Windows 11 Background Task Service (Port 8420)                                             |
|                                                                                                                               |
|   +-----------------------------------------------------------------------------------------------------------------------+   |
|   | Scheduled Task: "ProjectNolanDaemon" (Uvicorn / FastAPI)                                                              |   |
|   | • Trigger: AtLogOn                                                                                                    |   |
|   | • Crash Recovery: Auto-restart every 60s up to 999 times                                                              |   |
|   | • Battery Policy: AllowStartIfOnBatteries, DontStopIfGoingOnBatteries                                                 |   |
|   +-----------------------------------------------------------------------------------------------------------------------+   |
|                                                  |                                                                            |
|         +----------------------------------------+----------------------------------------+                                   |
|         |                                        |                                        |                                   |
|         v                                        v                                        v                                   |
|   +-----------------------+            +-----------------------+            +-----------------------+                         |
|   | Hydrogen Router v2    |            | Autonomy & Presence   |            | Hardware DPAPI Vault  |                         |
|   | • AST Code Slicing    |            | • Win32 Idle/Away     |            | • CryptProtectData    |                         |
|   | • Token Economizer    |            | • Cron / Git Watchers |            | • Local Machine Scope |                         |
|   | • Multi-Model Matrix  |            | • Event Bus Triggers  |            | • No Plaintext Secrets|                         |
|   +-----------------------+            +-----------+-----------+            +-----------------------+                         |
|                                                    |                                                                          |
|                                                    v Outbound Phone Trigger (Away + Tier 2/3)                                 |
|                                        +-----------------------+                                                              |
|                                        | Twilio + Gemini Live  |                                                              |
|                                        | • G.711 μ-law Codec   |                                                              |
|                                        | • Duplex Barge-in     |                                                              |
|                                        | • Voice Gate Approval |                                                              |
|                                        +-----------+-----------+                                                              |
+----------------------------------------------------|--------------------------------------------------------------------------+
                                                     |
                                                     v (Optional Secure Ingress)
+-------------------------------------------------------------------------------------------------------------------------------+
| Scheduled Task: "ProjectNolanTunnel" (Cloudflare Tunnel / Tailscale Funnel)                                                  |
| Exposes /api/v1/voice/twilio/* and /api/v1/siri/webhook to public Internet with Ingress Guard protection                      |
+-------------------------------------------------------------------------------------------------------------------------------+
```

---

## 2. Prerequisites & Environment Verification

Before deploying, ensure your Windows 11 machine has:
1. **Operating System**: Windows 11 (64-bit) with PowerShell 5.1 or PowerShell 7+.
2. **Python**: Python 3.12+ (Python 3.13 tested and verified).
3. **Node.js**: Node.js 20+ (Node v22 verified).
4. **Git**: Git for Windows installed on PATH.
5. **Optional Tunnels**: `cloudflared` (`winget install Cloudflare.cloudflared`) or `tailscale`.

Run the automated verification suite from the project root:
```powershell
.\nolan.ps1 test
```
All 87 tests across router, voice pipeline, orchestrator daemon, MCP bridges, and security suites must pass with zero errors.

---

## 3. Step 1: Encrypt Secrets in Windows DPAPI Vault

N.O.L.A.N. does **not** read API keys from unencrypted plaintext `.env` files in production. All credentials are encrypted using the Windows Data Protection API (DPAPI) and tied directly to your Windows user account.

Store your API keys using the `set-key` command:

```powershell
# Core Intelligence
.\nolan.ps1 set-key GEMINI_API_KEY "your-gemini-api-key"
.\nolan.ps1 set-key ANTHROPIC_API_KEY "your-anthropic-api-key"
.\nolan.ps1 set-key OPENAI_API_KEY "your-openai-api-key"

# Voice & Audio Subsystems
.\nolan.ps1 set-key WISPR_FLOW_API_KEY "your-wispr-flow-key"
.\nolan.ps1 set-key ELEVENLABS_API_KEY "your-elevenlabs-key"

# Autonomous Phone Calls (Twilio + Gemini Live)
.\nolan.ps1 set-key TWILIO_ACCOUNT_SID "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
.\nolan.ps1 set-key TWILIO_AUTH_TOKEN "your-twilio-auth-token"
.\nolan.ps1 set-key TWILIO_FROM_NUMBER "+1xxxxxxxxxx"
.\nolan.ps1 set-key USER_PHONE_NUMBER "+1xxxxxxxxxx"

# Remote Ingress Protection
.\nolan.ps1 set-key JARVIS_PUBLIC_URL "https://nolan.yourdomain.com"
.\nolan.ps1 set-key JARVIS_API_BEARER_TOKEN "your-generated-secure-token"

# Integrations
.\nolan.ps1 set-key CANVAS_API_TOKEN "your-canvas-lms-token"
.\nolan.ps1 set-key CANVAS_BASE_URL "https://canvas.instructure.com"
.\nolan.ps1 set-key HOME_ASSISTANT_URL "http://homeassistant.local:8123"
.\nolan.ps1 set-key HOME_ASSISTANT_TOKEN "your-long-lived-access-token"
```

Verify your stored keys:
```powershell
.\nolan.ps1 status
```

---

## 4. Step 2: Install 24/7 Windows Background Service

To run N.O.L.A.N. continuously without leaving a terminal window open, install it as a Windows Scheduled Task:

```powershell
# Option A: Standalone Local Service (no external tunnel)
.\nolan.ps1 install-service -KeyName none

# Option B: Production Service with Cloudflare Tunnel (Recommended)
.\nolan.ps1 install-service -KeyName cloudflared

# Option C: Production Service with Tailscale Funnel
.\nolan.ps1 install-service -KeyName tailscale
```

### What this configures:
1. **Task Name**: `ProjectNolanDaemon`
2. **Execution Trigger**: Automatically starts upon Windows User Log-on (`-AtLogOn`).
3. **Crash Resilience**: If the daemon terminates or errors, Windows automatically relaunches it within 60 seconds (`-RestartCount 999`, `-RestartInterval 1 min`).
4. **Power Continuity**: Configured with `-AllowStartIfOnBatteries` and `-DontStopIfGoingOnBatteries` so operations continue uninterrupted on laptops.
5. **Tunnel Sidecar**: Automatically registers and launches `ProjectNolanTunnel` alongside the daemon if `cloudflared` or `tailscale` was selected.

---

## 5. Step 3: Configure Remote Ingress & Ingress Guard

When running with a public URL (via Cloudflare Tunnel or Tailscale Funnel) to receive Twilio voice/SMS webhooks or iOS Siri commands, the built-in **Ingress Guard** middleware ensures security:

1. **Private Route Protection**: All internal management APIs (`/api/v1/keys/*`, `/api/v1/workspace/*`, `/api/v1/hooks/*`) are rejected with `401 Unauthorized` when accessed through a public tunnel. They can only be accessed locally (`127.0.0.1`).
2. **Twilio Signature Verification**: Requests to `/api/v1/voice/twilio/*` and `/api/v1/comms/twilio/sms` must provide a valid `X-Twilio-Signature` matching your `TWILIO_AUTH_TOKEN`.
3. **SMS Sender Whitelisting**: Inbound SMS commands are only processed if the sender matches `USER_PHONE_NUMBER`.
4. **One-Time Media Tokens**: WebSockets for audio streaming (`/ws/twilio/media/{call_id}`) require single-use, non-replayable tokens.

Test your tunnel directly from the CLI:
```powershell
.\nolan.ps1 tunnel cloudflared
```

---

## 6. Step 4: Build & Launch HUD Command Deck

The Next.js 15 HUD Command Deck provides visual mission control, DAG execution tracking, Monaco diff viewer, and system telemetry.

### Production Static Export:
```powershell
npm run build --prefix apps/hud-frontend
```

### Launching Native Desktop Window:
```powershell
.\nolan.ps1 launch
```
This boots all components and launches Microsoft Edge in dedicated application mode (`--app=http://localhost:3000 --window-size=1440,900`), providing a borderless, native desktop app experience without browser navigation bars or tabs.

### Create Desktop Shortcut:
```powershell
.\nolan.ps1 shortcut
```
Creates **`Project N.O.L.A.N.`** on your Windows Desktop. Double-clicking it launches the full system instantly.

---

## 7. Step 5: Autonomy & Outbound Voice Bridge Configuration

### Setting Up Twilio Voice & Gemini 3.8 Live:
1. In the Twilio Console, configure your Twilio Phone Number's Voice URL:
   * **Webhook URL**: `https://<YOUR_PUBLIC_TUNNEL_URL>/api/v1/voice/twilio/inbound`
   * **HTTP Method**: `POST`
2. Configure SMS Messaging URL:
   * **Webhook URL**: `https://<YOUR_PUBLIC_TUNNEL_URL>/api/v1/comms/twilio/sms`
   * **HTTP Method**: `POST`
3. Test an outbound call to your phone:
   ```powershell
   .\nolan.ps1 call-test "Production verification call from Nolan."
   ```
   Your phone will ring. Answer it and speak naturally. Nolan responds in real time with low-latency duplex audio and handles live barge-in interruptions.

### Managing Autonomous Hooks:
Inspect all registered hooks:
```powershell
.\nolan.ps1 hooks
```
Hooks can also be created, toggled, and tested visually in the HUD under the **Autonomy** view (`/autonomy`).

---

## 8. Step 6: iOS Siri Shortcuts Integration

Control Nolan from your iPhone, Apple Watch, or HomePod:
```powershell
.\nolan.ps1 siri
```
This generates:
* Schema: [ask_nolan_shortcut.json](file:///docs/siri_shortcuts/ask_nolan_shortcut.json)
* Pre-calculated HMAC-SHA256 signature for test requests.

Import the JSON definition into the Apple Shortcuts app to trigger voice commands with:
> *"Hey Siri, Ask Nolan"*

---

## 9. Day-to-Day Operations & Maintenance

| Action | PowerShell Command |
| :--- | :--- |
| **Check System Status** | `.\nolan.ps1 status` |
| **View Active Hooks** | `.\nolan.ps1 hooks` |
| **Inspect Token Budget** | `.\nolan.ps1 budget` |
| **Run Diagnostic Suite** | `.\nolan.ps1 test` |
| **Tile Windows (65/35)**| `.\nolan.ps1 tile` |
| **Stop All Services** | `.\nolan.ps1 stop` |
| **Uninstall Service** | `.\nolan.ps1 uninstall-service` |

### Log Files:
* Daemon Logs: `logs/nolan_daemon.log`
* Tunnel Logs: `logs/nolan_tunnel.log`
* PID Tracking: `.nolan_daemon.pid`

---

## 10. Disaster Recovery & Troubleshooting

### Port Conflicts (8420 or 3000):
```powershell
# Force terminate any orphaned processes on port 8420
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*8420*" } | Stop-Process -Force

# Force terminate any orphaned Node processes on port 3000
Get-Process node -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*next*" } | Stop-Process -Force
```

### Windows Scheduled Task Management:
You can inspect or trigger the task manually in Windows Task Scheduler:
```powershell
# Check scheduled task status
Get-ScheduledTask -TaskName "ProjectNolanDaemon"

# Start task manually
Start-ScheduledTask -TaskName "ProjectNolanDaemon"

# Stop task manually
Stop-ScheduledTask -TaskName "ProjectNolanDaemon"
```

### Database Integrity:
The local SQLite state store resides at `services/orchestrator-daemon/database/jarvis_state.db` using WAL mode. To vacuum or backup:
```powershell
python -c "import sqlite3; con = sqlite3.connect('services/orchestrator-daemon/database/jarvis_state.db'); con.execute('VACUUM'); con.close(); print('Database vacuumed.')"
```
