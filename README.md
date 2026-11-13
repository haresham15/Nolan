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
- `apps/hud-frontend`: Next.js 15 App Router + React 19 + Tailwind CSS tactical HUD command deck with 12 real-time modules, Zustand state management, and Monaco diff viewer.
- `services/orchestrator-daemon`: Python 3.12+ FastAPI backend running locally on port `8420` with LangGraph agent coordination, 4-tier permission enforcement, and WebSocket real-time events.
- `packages/contracts`: Shared Pydantic schemas and TypeScript interfaces for deterministic contracts across frontend and daemon.
- `packages/hydrogen-router`: Tier-0 intent classifier, semantic cache, DAG task planner, and token compression ledger.
- `packages/voice-pipeline`: OpenWakeWord, Silero VAD v5, Faster-Whisper STT, ElevenLabs Flash v2.5 / Kokoro-82M TTS fallback.
- `packages/mcp-servers`: Standard Model Context Protocol servers for Antigravity IDE, Claude worktrees, Home Assistant, Canvas LMS, and iOS Siri bridge.
- `design/tokens.json`: Deterministic DTCG 3-tier design tokens with brand-tinted OKLCH colors, fluid typography, and spring motion physics.

---

## Getting Started

### 1. Requirements
- Python 3.12+ (or 3.13)
- Node.js 20+ (v22 installed)
- Rust & Cargo (1.80+ installed)
- Google Antigravity IDE (`agy` CLI)

### 2. Orchestration Daemon Setup
```powershell
cd services/orchestrator-daemon
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8420 --reload
```

### 3. HUD Frontend Setup
```powershell
cd apps/hud-frontend
npm install
npm run dev
```

The HUD interface will be accessible at `http://localhost:3000` with the daemon active on `http://127.0.0.1:8420`.
