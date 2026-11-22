# Project N.O.L.A.N.
> **Nunu's Orchestrated Local Agent Network — Personal Desktop AI Orchestrator, Smart Home Hub & Multi-Agent Delegation Engine**  
> *Windows 11 Native Desktop Shell (Tauri v2 / Edge App Mode) • Next.js 15 HUD Deck • FastAPI & LangGraph Daemon (Port 8420) • 26 Physical & Software MCP Connectors • Twilio + Gemini 3.8 Live Voice Call Bridge*

---

## Architecture Overview

```text
                                  +---------------------------------------+
                                  |   Windows 11 Desktop (Alt+Space/Win+J)|
                                  |     Tauri v2 / Edge Native Shell      |
                                  +-------------------+-------------------+
                                                      |
                                                      v
                                  +---------------------------------------+
                                  | Next.js 15 HUD Command Deck (Port 3000|
                                  | 12 Telemetry Modules | Zustand Store  |
                                  +-------------------+-------------------+
                                                      |
                                           WebSocket / REST (8420)
                                                      |
                                                      v
+---------------------------------------------------------------------------------------------------------+
|                               FastAPI Orchestration Daemon (Port 8420)                                  |
|                                                                                                         |
|   +-----------------------+     +-------------------------------+     +-----------------------------+   |
|   |  Hydrogen Router v2   |     |  Four-Tier Permission Gate    |     |  Secret Redaction Engine    |   |
|   |  Tier-0 Triage (<80ms)| --> |  Tier 0 (Auto) | Tier 1 (Undo)| --> |  __JARVIS_SECRET_REDACTED__ |   |
|   |  AST Slicer & Cache   |     |  Tier 2 (Amber)| Tier 3 (2FA) |     |  Entropy & Pattern Scanner  |   |
|   +-----------------------+     +-------------------------------+     +-----------------------------+   |
|                                                 |                                                       |
|                                                 v                                                       |
|   +-------------------------------------------------------------------------------------------------+   |
|   |                                  Multi-Model Dispatch Matrix                                    |   |
|   |  * Gemini 4 Argon        : Architecture, System Design & PRD Decomposition                      |   |
|   |  * Claude (Opus/Sonnet)  : Core Software Engineering & Multi-File Implementation                |   |
|   |  * Gemini Flash on `agy` : Rapid Micro-Edits, Tailwind CSS, Lint Fixes inside Antigravity       |   |
|   |  * Gemini Pro + ChatGPT  : Academic Split-Brain Assignment & Syllabus Synthesis                 |   |
|   +-------------------------------------------------------------------------------------------------+   |
|                                                 |                                                       |
|                                                 v                                                       |
|   +-------------------------------------------------------------------------------------------------+   |
|   |                    Autonomous Event Bus & Outbound Voice Call Bridge                            |   |
|   |  * Hook Engine           : Cron, Interval, File/Git Watchers, Webhooks, Presence (Idle/Away)    |   |
|   |  * Twilio + Gemini Live  : Outbound Phone Calls with Duplex Barge-in & Verbal Gate Approvals     |   |
|   +-------------------------------------------------------------------------------------------------+   |
|                                                 |                                                       |
|                                                 v                                                       |
|   +-------------------------------------------------------------------------------------------------+   |
|   |                           MCP Server Pool (STDIO & Streamable HTTP/SSE)                         |   |
|   |  • mcp-antigravity  • mcp-claude-code   • mcp-academic-split  • mcp-smart-home (Hue/Matter/HA)  |   |
|   |  • mcp-siri-bridge  • mcp-devtools      • mcp-workspace       • mcp-creative-media (DaVinci/Mus)|   |
|   +-------------------------------------------------------------------------------------------------+   |
|                                                 |                                                       |
|                                                 v                                                       |
|   +-------------------------------------------------------------------------------------------------+   |
|   |                                Persistence & Memory Layer                                       |   |
|   |  • SQLite3 + WAL Mode (with Postgres 16 / pgvector upgrade path)                                |   |
|   |  • Windows DPAPI Credential Vault (Hardware-Bound DPAPI Secrets)                                |   |
|   +-------------------------------------------------------------------------------------------------+   |
+---------------------------------------------------------------------------------------------------------+
```

---

## Monorepo Layout

- `apps/desktop-shell`: Native Tauri v2 (Rust) system-tray resident desktop shell with global hotkey hooks (`Alt + Space`, `Win + J`), Windows Graphics Capture API, and WASAPI loopback.
- `apps/hud-frontend`: Next.js 15 App Router + React 19 + Tailwind CSS tactical HUD command deck with 12 real-time modules, Zustand state management, Monaco diff viewer, and Antigravity-style organization sidebar.
- `services/orchestrator-daemon`: Python 3.12+ FastAPI backend running locally on port `8420` with LangGraph agent coordination, 4-tier permission enforcement, WebSocket real-time events, autonomous hook engine, and workspace file indexing.
- `packages/contracts`: Shared Pydantic schemas and TypeScript interfaces for deterministic contracts across frontend and daemon.
- `packages/hydrogen-router`: Tier-0 intent classifier, semantic cache, AST code slicer, DAG task planner, and token compression ledger.
- `packages/voice-pipeline`: Wispr Flow speech auto-editing & context-aware dictation, OpenWakeWord, Silero VAD v5, Faster-Whisper STT, ElevenLabs Flash v2.5 / Kokoro-82M TTS fallback.
- `packages/mcp-servers`: Standard Model Context Protocol servers for Antigravity IDE (`agy`), Claude worktrees, Home Assistant, Canvas LMS, and iOS Siri bridge.
- `design/tokens.json`: Deterministic DTCG 3-tier design tokens with brand-tinted OKLCH colors, fluid typography, and spring motion physics.
- `nolan.ps1`: Windows 11 desktop CLI launcher and automation script managing daemon services, HUD deck, tests, DPAPI vault, background service lifecycle, and tunnels.
- `docs/PRODUCTION_DEPLOYMENT_GUIDE.md`: Comprehensive step-by-step production deployment manual for Windows 11.

---

## Key Capabilities

1. **Model-as-MCP Architecture**: Leverages local authenticated `agy` (Google Antigravity) and `claude` CLI sessions as native MCP servers—zero raw cloud API keys required in local configuration.
2. **Wispr Flow Context-Aware Speech Auto-Editing**: Strips verbal filler words (`um`, `uh`, `like`), resolves spoken self-corrections in real time, and biases technical vocabulary based on the active foreground window.
3. **24/7 Autonomous Proactive Hooks**: Event-driven automation engine monitoring git repositories, system events, cron schedules, interval triggers, and user away/presence state (`Win32 GetLastInputInfo`).
4. **Twilio + Gemini 3.8 Live Voice Call Bridge**: When critical Tier-2 or Tier-3 events trigger while you are away from your desk, Nolan initiates an outbound phone call over PSTN with bidirectional audio streaming, real-time barge-in, and verbal gate authorization.
5. **Hydrogen Router v2 & AST Code Slicing**: Extracts only relevant function/class AST nodes and pruned dependency subgraphs before routing to LLMs, saving 40-75% token volume.
6. **4-Tier Permission Guardrail Engine**: Tier-0 (Auto-exec), Tier-1 (Soft Revert / Undo), Tier-2 (Amber Approval Prompt), and Tier-3 (Hardware-Gated Passkey Confirmation) with 100% regex/entropy secret scrubber (`__JARVIS_SECRET_REDACTED__`).

---

## Master CLI Reference (`.\nolan.ps1`)

All system operations, testing, credential management, and service control are unified in `nolan.ps1`:

| Command | Description |
| :--- | :--- |
| `.\nolan.ps1 launch` | **Recommended 1-Click Launch**: Boots daemon and HUD, opening dedicated native desktop app window |
| `.\nolan.ps1 start` | Starts background FastAPI daemon (:8420) and Next.js HUD (:3000) with PID tracking |
| `.\nolan.ps1 stop` | Gracefully terminates all background Nolan processes |
| `.\nolan.ps1 status` | Comprehensive audit: ports 8420/3000, active window telemetry, DPAPI vault keys, STT status |
| `.\nolan.ps1 test` | Executes full 87-test Pytest verification suite + Next.js TypeScript validation |
| `.\nolan.ps1 set-key <KEY> <VAL>` | Encrypts credentials securely inside Windows DPAPI hardware-bound vault |
| `.\nolan.ps1 install-service` | Registers 24/7 Windows Scheduled Task auto-start with crash recovery and battery survival |
| `.\nolan.ps1 uninstall-service` | Unregisters Windows Scheduled Tasks cleanly |
| `.\nolan.ps1 tunnel [cloudflared]`| Exposes port 8420 via Cloudflare Tunnel or Tailscale Funnel for webhooks & remote access |
| `.\nolan.ps1 call-test [reason]` | Triggers diagnostic outbound voice call via Twilio + Gemini Live bridge |
| `.\nolan.ps1 hooks` | Lists all active autonomous triggers, event types, cooldowns, and severities |
| `.\nolan.ps1 budget` | Inspects current token expenditure and cost breakdown across models |
| `.\nolan.ps1 shortcut` | Creates 1-click `Project N.O.L.A.N.` Windows desktop shortcut |
| `.\nolan.ps1 tile` | Tiles GlazeWM windows into 65% / 35% deep engineering split |
| `.\nolan.ps1 mcps` | Lists connected Model Context Protocol client pool |
| `.\nolan.ps1 siri` | Generates iOS Siri Shortcut schema & HMAC-SHA256 authenticated payload |

---

## Production Deployment on Windows 11

For a complete guide on running N.O.L.A.N. 24/7 as a permanent, auto-recovering background production system with remote access, read the [Production Deployment Guide](file:///docs/PRODUCTION_DEPLOYMENT_GUIDE.md).

Quick summary:
```powershell
# 1. Store API credentials in Windows DPAPI Vault
.\nolan.ps1 set-key GEMINI_API_KEY "your-key"
.\nolan.ps1 set-key WISPR_FLOW_API_KEY "your-key"
.\nolan.ps1 set-key TWILIO_ACCOUNT_SID "your-sid"
.\nolan.ps1 set-key TWILIO_AUTH_TOKEN "your-token"
.\nolan.ps1 set-key TWILIO_FROM_NUMBER "+1..."
.\nolan.ps1 set-key USER_PHONE_NUMBER "+1..."

# 2. Register Windows 24/7 Scheduled Task Service (Survives reboots & crashes)
.\nolan.ps1 install-service -Tunnel cloudflared

# 3. Create Windows Desktop Shortcut
.\nolan.ps1 shortcut

# 4. Verify system health
.\nolan.ps1 status
.\nolan.ps1 test
```
