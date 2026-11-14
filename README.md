# Project J.A.R.V.I.S.
> **Just A Rather Very Intelligent System — Personal Desktop AI Orchestrator, Smart Home Hub & Multi-Agent Delegation Engine**  
> *Windows 11 Native Desktop Shell (Tauri v2) • Next.js 15 HUD Deck • FastAPI & LangGraph Daemon (Port 8420) • 26 Physical & Software MCP Connectors*

---

## Architecture Overview

```text
                                  +---------------------------------------+
                                  |   Windows 11 Desktop (Alt+Space/Win+J)|
                                  |     Tauri v2 Native Rust Shell        |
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
|   |  Hydrogen Router      |     |  Four-Tier Permission Gate    |     |  Secret Redaction Engine    |   |
|   |  Tier-0 Triage (<80ms)| --> |  Tier 0 (Auto) | Tier 1 (Undo)| --> |  __JARVIS_SECRET_REDACTED__ |   |
|   |  Semantic Vector Cache|     |  Tier 2 (Amber)| Tier 3 (2FA) |     |  Entropy & Pattern Scanner  |   |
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
|   |                           MCP Server Pool (STDIO & Streamable HTTP/SSE)                         |   |
|   |  • mcp-antigravity  • mcp-claude-code   • mcp-academic-split  • mcp-smart-home (Hue/Matter/HA)  |   |
|   |  • mcp-siri-bridge  • mcp-devtools      • mcp-workspace       • mcp-creative-media (DaVinci/Mus)|   |
|   +-------------------------------------------------------------------------------------------------+   |
|                                                 |                                                       |
|                                                 v                                                       |
|   +-------------------------------------------------------------------------------------------------+   |
|   |                                Persistence & Memory Layer                                       |   |
|   |  • PostgreSQL 16 + pgvector (with SQLite-vec fallback)                                          |   |
|   |  • Redis / In-Memory Session Cache                                                              |   |
|   |  • Windows Credential Manager / OS Keyring                                                      |   |
|   +-------------------------------------------------------------------------------------------------+   |
+---------------------------------------------------------------------------------------------------------+
```

---

## Monorepo Layout

- `apps/desktop-shell`: Native Tauri v2 (Rust) system-tray resident desktop shell with global hotkey hooks (`Alt + Space`, `Win + J`), Windows Graphics Capture API, and WASAPI loopback.
- `apps/hud-frontend`: Next.js 15 App Router + React 19 + Tailwind CSS tactical HUD command deck with 12 real-time modules, Zustand state management, Monaco diff viewer, and Antigravity-style organization sidebar.
- `services/orchestrator-daemon`: Python 3.12+ FastAPI backend running locally on port `8420` with LangGraph agent coordination, 4-tier permission enforcement, WebSocket real-time events, and workspace file indexing.
- `packages/contracts`: Shared Pydantic schemas and TypeScript interfaces for deterministic contracts across frontend and daemon.
- `packages/hydrogen-router`: Tier-0 intent classifier, semantic cache, DAG task planner, and token compression ledger.
- `packages/voice-pipeline`: Wispr Flow speech auto-editing & context-aware dictation, OpenWakeWord, Silero VAD v5, Faster-Whisper STT, ElevenLabs Flash v2.5 / Kokoro-82M TTS fallback.
- `packages/mcp-servers`: Standard Model Context Protocol servers for Antigravity IDE (`agy`), Claude worktrees, Home Assistant, Canvas LMS, and iOS Siri bridge.
- `design/tokens.json`: Deterministic DTCG 3-tier design tokens with brand-tinted OKLCH colors, fluid typography, and spring motion physics.
- `jarvis.ps1`: Windows 11 desktop CLI launcher and automation script managing daemon services, HUD deck, tests, and Windows DPAPI credential vault.

---

## Key Superpowers

1. **Model-as-MCP Architecture**: Leverages local authenticated `agy` (Google Antigravity) and `claude` CLI sessions as native MCP servers—zero raw cloud API keys required in local configuration.
2. **Wispr Flow Context-Aware Speech Auto-Editing**: Strips verbal filler words (`um`, `uh`, `like`), resolves spoken self-corrections in real time, and biases technical vocabulary based on the active foreground window.
3. **Antigravity Workspace & Organization Sidebar**: 6-tab collapsible activity rail (`Ctrl+B`) organizing Workspace Files, Task Runs DAG history, Project Artifacts Vault, Canvas University Courses, and Smart Home Zones.
4. **In-HUD Sandbox Code & Artifact Reader**: Syntax-highlighted in-HUD viewer with line numbers and 1-click actions: "Ask Argon to Explain", "agy Flash Edit", and clipboard export.
5. **4-Tier Permission Guardrail Engine**: Tier-0 (Auto-exec), Tier-1 (Soft Revert / Undo), Tier-2 (Amber Approval Prompt), and Tier-3 (Hardware-Gated Passkey Confirmation) with 100% regex/entropy secret scrubber (`__JARVIS_SECRET_REDACTED__`).

---

## Getting Started

### 1-Click Launch (Recommended for Windows 11)
```powershell
.\jarvis.ps1 launch
```
Or double-click the **`Project J.A.R.V.I.S.`** shortcut on your Windows desktop.

### CLI Management
```powershell
.\jarvis.ps1 status    # Audits subsystems, active window telemetry, and DPAPI vault
.\jarvis.ps1 test      # Executes full 71-test Pytest suite & TypeScript validation
.\jarvis.ps1 dev       # Starts background FastAPI daemon (8420) and Next.js HUD (3000)
.\jarvis.ps1 stop      # Gracefully shuts down all background services
```

The HUD interface will be accessible at `http://localhost:3000` with the daemon active on `http://127.0.0.1:8420`.
