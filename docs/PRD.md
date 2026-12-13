# Project N.O.L.A.N. (formerly J.A.R.V.I.S.) — Master Product Requirements Document (PRD) & As-Built Technical Specification

**Subtitle:** Nunu's Orchestrated Local Agent Network — Personal Desktop AI Orchestrator, Browser Copilot, Smart Home Hub & Multi-Agent Delegation Engine  
**Version:** 2.1 (As-Built Unified Spec)  
**Target Platform:** Windows 11 Primary (Tauri v2 Rust Shell + Next.js 15 HUD + FastAPI/LangGraph Daemon + Chrome/Dia MV3 Extension)  

---

## 1. Executive Summary & Current State

Project **N.O.L.A.N.** (rebranding in progress from **Project J.A.R.V.I.S.**) is a local-first, low-latency desktop command center, multi-agent orchestration daemon, and browser copilot. It unifies local developer workflows (`agy` / Antigravity IDE, `claude` CLI, Git, GlazeWM), academic pipelines (Canvas LMS + Gemini/ChatGPT split-brain), browser context (Dia extension), physical smart-home connectors, and outbound voice escalation (Twilio + Gemini Live) behind a single FastAPI control plane on port `8420`.

### Current Implementation Snapshot
- **Implemented Core:** FastAPI + LangGraph daemon (`services/orchestrator-daemon`), SQLite3 WAL persistence (`jarvis_local.db`), Neon Control Plane (`NeonOrchestrator` + 4 `HydrogenProfile` workers), Hydrogen Router v2 (`ast_slicer.py`, `router.py`), Autonomous Hook Engine (`CRON`, `INTERVAL`, `EVENT`, `WEBHOOK`, `PRESENCE`), 4-tier Permission Engine, DPAPI Keyring Bridge, Secret Scrubber, 8-server MCP manifest, Wispr Flow + Voice Pipeline, Twilio + Gemini Live outbound/inbound voice bridge, Next.js 15 HUD (12 views), `@nolan/orb-core` 3D WebGL sphere, Chrome/Dia MV3 extension, and Tauri v2 tray shell + `nolan.ps1` Windows CLI.
- **In-Progress / Transitional:** Brand migration from `J.A.R.V.I.S.` to `N.O.L.A.N.` (legacy `jarvis.ps1`, `jarvis_local.db`, `useJarvisHudStore`, `__JARVIS_SECRET_REDACTED__`, and `design/tokens.json` titles remain).
- **Planned / Upgrade Paths:** PostgreSQL 16 + `pgvector` and Redis remain documented upgrade targets; current runtime persistence is SQLite3 + WAL.

---

## 2. Monorepo Layout

```text
CustomJarvisConnector/
├── apps/
│   ├── desktop-shell/           # Tauri v2 (Rust) Windows 11 tray-resident shell & splash handoff
│   ├── dia-extension/           # Chrome/Dia MV3 extension (DOM pruner, highlighter, Gemini inspector, sidepanel)
│   └── hud-frontend/            # Next.js 15 App Router + React 19 + Tailwind CSS + Zustand HUD (port 3000)
├── services/
│   └── orchestrator-daemon/     # Python 3.12+ FastAPI + LangGraph daemon (port 8420)
│       ├── adapters/            # agy, claude, gemini_web_bridge, health_watchdog, windows_process, bus_mcp_hub
│       ├── agents/              # agent_matrix.py
│       ├── autonomy/            # event_bus.py, hook_engine.py, presence.py, watchers.py
│       ├── comms/               # audio_codec.py, channels.py, notification_router.py, twilio_gemini_bridge.py
│       ├── database/            # db.py, schema.sql (SQLite3 WAL)
│       ├── engine/              # dag_executor.py
│       ├── integrations/        # git_engine.py, glazewm.py, screen_capture.py
│       ├── mcp/                 # client_pool.py
│       ├── neon/                # orchestrator.py, hydrogen_runtime.py, dia_bridge.py, mcp_hub.py, native_tools.py, skill_loader.py
│       ├── protocols/           # protocol_engine.py (8 proactive protocols)
│       ├── security/            # keyring_bridge.py, path_sandbox.py, permission_engine.py, secret_scrubber.py
│       ├── skills/              # dia-page-audit, github-pr-triage
│       ├── telemetry/           # hardware.py, window_tracker.py
│       └── workspace/           # workspace_service.py
├── packages/
│   ├── contracts/               # Shared Pydantic (Python) & TypeScript schemas
│   ├── hydrogen-router/         # Tier-0 router, AST code slicer (ast_slicer.py)
│   ├── mcp-servers/             # servers_manifest.json & mcp_bridges (Antigravity, Claude, Smart Home, Siri, etc.)
│   ├── nolan-orb/               # @nolan/orb-core (Three.js / R3F / Postprocessing + audio pipeline)
│   └── voice-pipeline/          # Wispr Flow auto-edit, OpenWakeWord, Silero VAD, Faster-Whisper STT, ElevenLabs/Kokoro TTS
├── design/
│   └── tokens.json              # DTCG 3-tier OKLCH design tokens
├── docs/
│   ├── PRD.md                   # This specification
│   ├── PRODUCTION_DEPLOYMENT_GUIDE.md
│   └── siri_shortcuts/          # ask_jarvis_shortcut.json, ask_nolan_shortcut.json
├── nolan.ps1 / jarvis.ps1       # Windows 11 CLI launcher, DPAPI vault, service & tunnel manager
└── package.json                 # npm workspaces root (nolan-core)
```

---

## 3. Core Architecture & Control Plane

### 3.1 Hydrogen Router v2 & AST Slicing
- **Intent Triage & Routing (`packages/hydrogen-router/hydrogen_router/router.py`):** Classifies incoming commands, checks semantic cache (`semantic_cache` table), and tracks token savings in `token_usage_ledger`.
- **AST Code Slicer (`ast_slicer.py`):** Extracts targeted function/class AST nodes and pruned dependency subgraphs before LLM dispatch (`/api/v1/context/slice`), reducing prompt token volume.
- **Budget & Ledger:** Exposed via `GET /api/v1/hydrogen/budget`.

### 3.2 Neon Control Plane & Ephemeral Worker Runtime
Implemented in `services/orchestrator-daemon/neon/`:
- **NeonOrchestrator (`orchestrator.py`):**
  - Classifies goals into `FAST_PATH` vs. `DEEP_PATH`.
  - Compiles structured JSON `ExecutionPlan` DAGs (`PlanStep` nodes with dependencies and `WorkerStepCall` lists).
  - Lazy-matches `SKILL.md` metadata via `skill_loader.py` and injects full SOPs only into assigned workers.
  - Dispatches independent worker waves in parallel (`asyncio.gather`) and streams live telemetry (`PLAN_CREATED`, `AGENT_SPAWNED`, `TOOL_CALLED`, `APPROVAL_REQUIRED`, `ARTIFACT_READY`, `AGENT_FAILED`) over WebSocket.
  - Supports HITL pause/resume (`_paused_workers` bounded `OrderedDict`).
- **Four Hydrogen Worker Profiles (`hydrogen_runtime.py`):**
  - `hydrogen-browser`: Fast multimodal — Dia DOM, screenshot, highlight, click.
  - `hydrogen-dev`: High-precision coding — Filesystem, GitHub, Terminal, Context7.
  - `hydrogen-intel`: High-context retrieval — Web search, Firecrawl, Vector/Memory.
  - `hydrogen-ops`: Fast tool-calling — Calendar, Email, Smart Home, OS automation.
  - Each worker executes a bounded ReAct loop (`max_steps=8`, strict token budget, tool allowlisting via `mcp_hub.py`, and Tier-1+ approval pauses).

### 3.3 Multi-Model Dispatch & Adapters
- **Model-as-MCP & CLI Bridges (`services/orchestrator-daemon/adapters/`):**
  - `agy_adapter.py` / `antigravity_bridge.py`: Local Google Antigravity IDE (`agy`) CLI & hook integration (`/hooks/antigravity`, `/api/v1/connectors/antigravity/inject_hooks`).
  - `claude_adapter.py`: Anthropic Claude Code CLI & git worktree runner.
  - `gemini_web_bridge.py`: Authenticated Gemini Web bridge (`/api/v1/voice/gemini_web/*`, `/api/v1/connectors/gemini_auth_window`).
  - `health_watchdog.py` & `windows_process.py`: Connector health monitoring (`/api/v1/connectors/health`) and OS process management.
- **Academic Split-Brain (`mcp-academic-split`):** Dual-dispatch pipeline combining Canvas LMS rubric/assignment ingestion with parallel Gemini Pro + ChatGPT synthesis and cross-verification.

---

## 4. Autonomous Event Bus, Hook Engine & Proactive Protocols

### 4.1 Declarative Hook Engine (`services/orchestrator-daemon/autonomy/`)
- **Trigger Types:** `CRON` (`croniter`), `INTERVAL`, `EVENT`, `WEBHOOK`, and `PRESENCE` (Win32 `GetLastInputInfo` idle/away tracking via `presence.py`).
- **Safety & Noise Controls:** Per-hook cooldown suppression, `only_when_away` gating, quiet-hours bypass flags, safe predicate condition matching (no `eval()`), and a strict Tier-0/Tier-1 autonomous permission ceiling (Tier-2 escalates to HITL/notification; Tier-3 is blocked).
- **Watchers & Bus:** `event_bus.py` and `watchers.py` (with cursor/error state persisted in `watcher_state`) emit events to `hook_engine.py`, recording executions in `hook_runs`.

### 4.2 Proactive Protocols (`services/orchestrator-daemon/protocols/protocol_engine.py`)
Triggered via `POST /api/v1/protocols/{protocol_id}/trigger`, orchestrating live calls across MCP servers, GlazeWM, hardware telemetry, git engine, and smart home bridges with offline fallbacks (e.g., `MORNING_BOOT` lighting, calendar, Canvas assignments, hardware summary, and git status).

---

## 5. Multi-Modal Voice, Comms & Browser Copilot

### 5.1 Voice Pipeline & Wispr Flow (`packages/voice-pipeline`)
- **Input & Wake-Word:** `wakeword.py` (OpenWakeWord), `vad.py` (Silero VAD), `stt.py` (Faster-Whisper).
- **Wispr Flow (`wispr_flow.py`):** Context-aware speech auto-editing (filler word removal, spoken self-correction resolution, active-window vocabulary biasing) exposed via `POST /api/v1/voice/auto_edit` and `POST /api/v1/voice/transcribe`.
- **TTS:** `tts.py` (ElevenLabs Flash v2.5 primary, Kokoro local fallback) and provider switching via `/api/v1/voice/providers`.

### 5.2 Twilio + Gemini Live Outbound/Inbound Bridge (`services/orchestrator-daemon/comms/`)
- **Escalation & Comms:** `twilio_gemini_bridge.py`, `audio_codec.py`, `channels.py`, and `notification_router.py`.
- When critical events trigger while the user is away, the daemon initiates outbound PSTN calls (`/api/v1/voice/call`) or handles inbound calls (`/api/v1/voice/twilio/inbound`) and SMS (`/api/v1/comms/twilio/sms`), streaming bidirectional audio over `/ws/twilio/media/{call_id}` with Gemini Live and logging transcripts/tools to `voice_calls`.

### 5.3 Dia Browser Extension (`apps/dia-extension`) & 3D Orb (`packages/nolan-orb`)
- **Dia MV3 Extension:** Injects a Shadow DOM overlay (`Ctrl+Shift+N`) with `domPruner.ts` (PII-safe DOM pruning), `highlighter.ts`, `geminiInspector.ts`, and a React `SidePanelApp.tsx` connected to the daemon over `ws://127.0.0.1:8420/ws/dia` (`neon/dia_bridge.py`).
- **3D Neural Sphere (`@nolan/orb-core`):** Audio-reactive Three.js / React Three Fiber orb with custom shaders and Web Audio worklets (`capture-processor.js`, `playback-processor.js`), embedded in both the HUD (`OrbView`, `NolanMiniOrb`) and Dia side panel.

---

## 6. MCP Ecosystem & OS Integrations

### 6.1 Manifested MCP Servers (`packages/mcp-servers/servers_manifest.json`)
| Server ID | Transport | Capabilities |
| :--- | :--- | :--- |
| `mcp-antigravity` | STDIO (`agy mcp serve`) | `read_file`, `edit_file`, `agy_cli_exec` |
| `mcp-claude-code` | STDIO (`claude mcp serve`) | `worktree_create`, `worktree_exec` |
| `mcp-academic-split` | STDIO | `fetch_canvas_rubric`, `dual_dispatch_synthesis`, `list_active_courses`, `list_upcoming_assignments`, `export_assignment_deliverable` |
| `mcp-smart-home` | STDIO | `set_lighting` (brightness, Kelvin, RGB), `trigger_scene` (`DEEP_CODE`, `CINEMA`, `SLEEP`) |
| `mcp-siri-bridge` | HTTP-SSE (`/api/v1/siri/webhook`) | `send_push_notification`, `set_ios_alarm` (HMAC-SHA256 iOS Shortcuts) |
| `mcp-devtools` | STDIO | `git_status`, `github_create_pr`, `get_active_window` |
| `mcp-workspace` | STDIO | `create_gdoc`, `list_calendar_events` |
| `mcp-creative-media` | STDIO | `davinci_render_status`, `spotify_control`, `switch_audio_device`, `list_audio_devices` |

### 6.2 Desktop & Workspace Integrations (`services/orchestrator-daemon/integrations/`, `telemetry/`, `workspace/`)
- **GlazeWM (`glazewm.py`):** Window tiling presets (`POST /api/v1/glazewm/tile`).
- **Screen & Window Telemetry (`screen_capture.py`, `window_tracker.py`, `hardware.py`):** Active foreground window detection, screen capture/OCR context, and CPU/RAM/GPU/disk telemetry.
- **Git & Workspace (`git_engine.py`, `workspace_service.py`):** Live diff inspection, commit history, soft revert, project switching, file tree/preview, and artifact/zone listing.

---

## 7. Frontend HUD Specification (`apps/hud-frontend`)

- **Shell (`page.tsx`):**
  - `TopBar` (global status, active window/protocol indicators)
  - `NavigationRail` (collapsible 220px/64px sidebar across 12 routes)
  - `RightInspector` (contextual telemetry & permission inbox)
  - `ContextualVoiceDock` & `AcousticVoiceBar` (live Web Audio mic analyser)
  - `ApprovalModal`, `SpotlightCommandBar`, `FilePreviewModal`, `McpExplorerModal`
- **12 Route Views (`apps/hud-frontend/src/components/views/`):**
  1. `OverviewView` — Mission overview, active telemetry, and quick actions
  2. `OrbView` — Full-viewport 3D Nolan Neural Sphere & voice state
  3. `CommandView` — Central command stream, model badges, and live diffs
  4. `AutonomyView` — Hook rules, presence state, watchers, and run history
  5. `RunsView` — Live Hydrogen/Neon DAG visualizer and execution trace
  6. `ProjectsView` — Antigravity-style workspace sidebar, file tree, and `CodeDiffViewer`
  7. `StudyView` — `AcademicSplitDeck` (Canvas rubric + Gemini/ChatGPT side-by-side)
  8. `EnvironmentView` — `LightingMatrix`, scene presets, and GlazeWM tiling
  9. `AgentsView` — Model matrix, token ledger, and Neon worker profiles
  10. `MemoryView` — `MemoryVault` searchable episodic memory explorer
  11. `IntegrationsView` — MCP server pool, Dia extension, Siri, and Twilio status
  12. `SettingsView` — DPAPI credentials, voice providers, and system health
- **Design System (`design/tokens.json`):** DTCG 3-tier tokens (`primitive`, `semantic`, `component`) built on brand-tinted OKLCH palettes (`arc-cyan`, `armor-gold`, `forged-carbon`).

---

## 8. Security, Permission Architecture & Guardrails

### 8.1 Four-Tier Permission Matrix (`services/orchestrator-daemon/security/permission_engine.py`)
| Tier | Risk Level | Trigger Examples | Enforcement |
| :--- | :--- | :--- | :--- |
| **Tier 0** | Safe (Green) | Read-only queries, file reads, local IoT state | **Auto-Execute**; logged to `permission_audit_log`. |
| **Tier 1** | Soft (Blue) | `create_draft`, `stage_file`, `write_branch`, `add_task`, `antigravity_edit` | **Soft Execute + Undo Stack**; 1-click revert. |
| **Tier 2** | Amber (Medium-High) | `send_email`, `git_push`, `modify_calendar`, `npm_install`, `pip_install`, `execute_terminal`, `overwrite_file` | **Explicit HITL Gate**; pauses worker/DAG until resolved via `POST /api/v1/permissions/{gate_id}/resolve`. |
| **Tier 3** | Critical (Red) | `delete`, `drop`, `destroy`, `format`, `unlock_door`, `transfer_funds`, `rm -rf`, `DROP TABLE` | **Hard Block / 2FA Gate**; blocked by default and strictly forbidden in autonomous hooks. |

### 8.2 Hard Boundary Controls
- **Path Sandboxing (`path_sandbox.py`):** Restricts file operations to whitelisted workspace roots.
- **Secret Scrubber (`secret_scrubber.py`):** Regex and entropy scanner replaces detected credentials with `__JARVIS_SECRET_REDACTED__` prior to external dispatch.
- **DPAPI Credential Vault (`keyring_bridge.py`):** Hardware-bound Windows DPAPI encryption for API keys and tokens (`.\nolan.ps1 set-key <KEY> <VAL>`).
- **Emergency Abort:** `POST /api/v1/abort` halts active streams and tasks.

---

## 9. Database Schema (SQLite3 WAL — `services/orchestrator-daemon/database/schema.sql`)

| Table | Purpose |
| :--- | :--- |
| `sessions` | Active session ID, `started_at`, `active_protocol`, `active_repo_path`. |
| `messages` | Conversation log (`USER`, `JARVIS`, `SUBAGENT`; modes `VOICE`, `TEXT`, `FILE`, `SIRI`). |
| `dag_executions` | Hydrogen intent JSON, DAG structure JSON, status, `execution_time_ms`. |
| `subagent_tasks` | Per-node `model_target`, `tokens_in`, `tokens_out`, `latency_ms`, `result_summary`. |
| `permission_audit_log` | Tier, `mcp_server`, `tool_name`, `payload_preview`, `resolution` (`AUTO`, `APPROVED`, `DENIED`, `REVERTED`). |
| `episodic_memories` | Namespaced long-term facts with `confidence_score`. |
| `iot_entity_cache` | Cached smart-home entities, domains, friendly names, and `state_json`. |
| `hooks` / `hook_runs` | Declarative trigger rules, cooldowns, `only_when_away`, and execution audit history. |
| `notifications` | Severity, title/body, source hook/gate ID, delivery channels, and `ack_status`. |
| `voice_calls` | Twilio `call_sid`, direction, `to_number`, status, `transcript_json`, `tools_invoked_json`, duration. |
| `watcher_state` | Per-watcher cursor JSON, status, `error_count`, `events_emitted`, `last_poll_at`. |
| `semantic_cache` | Namespaced prompt cache with `est_tokens` and TTL `expires_at`. |
| `token_usage_ledger` | Per-call token accounting, `cache_hit`, and `tokens_saved`. |

---

## 10. Daemon REST & WebSocket API (`http://127.0.0.1:8420`)

### 10.1 Core, Neon & Permissions
- `GET /health`, `WS /ws/hud`, `WS /ws/dia`
- `POST /api/v1/command`, `POST /api/v1/abort`
- `POST /api/v1/neon/dispatch`, `GET /api/v1/neon/skills`, `GET /api/v1/neon/tools`
- `POST /api/v1/permissions/{gate_id}/resolve`
- `POST /api/v1/protocols/{protocol_id}/trigger`
- `GET /api/v1/hydrogen/budget`, `POST /api/v1/context/slice`

### 10.2 Autonomy, Watchers & Notifications
- `GET /api/v1/autonomy/status`, `POST /api/v1/autonomy/pause`, `POST /api/v1/autonomy/presence`
- `GET /api/v1/hooks`, `POST /api/v1/hooks`, `DELETE /api/v1/hooks/{hook_id}`
- `POST /api/v1/hooks/{hook_id}/toggle`, `POST /api/v1/hooks/{hook_id}/trigger`, `POST /api/v1/hooks/{hook_id}/snooze`
- `POST /api/v1/hooks/webhook/{hook_id}`, `GET /api/v1/hooks/runs`
- `GET /api/v1/watchers`, `POST /api/v1/watchers/{watcher_name}/poll`
- `GET /api/v1/notifications`, `POST /api/v1/notifications/{notification_id}/ack`, `POST /api/v1/notifications/test`

### 10.3 Voice, Twilio, Siri & Gemini Web
- `GET /api/v1/voice/providers`, `POST /api/v1/voice/provider`
- `POST /api/v1/voice/auto_edit`, `POST /api/v1/voice/transcribe`, `POST /api/v1/voice/ephemeral_token`
- `GET /api/v1/voice/calls`, `POST /api/v1/voice/call`, `POST /api/v1/voice/twilio/inbound`, `POST /api/v1/comms/twilio/sms`, `WS /ws/twilio/media/{call_id}`
- `GET /api/v1/voice/gemini_web/status`, `POST /api/v1/voice/gemini_web/send`, `POST /api/v1/voice/gemini_web/auth`
- `POST /api/v1/siri/webhook`

### 10.4 Workspace, MCP, IoT, Telemetry & Connectors
- `GET /api/v1/workspace/projects`, `POST /api/v1/workspace/projects/select`, `POST /api/v1/workspace/projects/open`
- `GET /api/v1/workspace/tree`, `GET /api/v1/workspace/file`, `GET /api/v1/workspace/artifacts`, `GET /api/v1/workspace/tasks/history`, `GET /api/v1/workspace/academic`, `GET /api/v1/workspace/zones`
- `GET /api/v1/mcp/servers`, `POST /api/v1/mcp/{server_name}/call`, `GET /mcp/tools`, `POST /mcp/tools/call`
- `GET /api/v1/telemetry/iot`, `POST /api/v1/telemetry/iot/lighting`, `GET /api/v1/telemetry/hardware`, `GET /api/v1/telemetry/active_window`
- `GET /api/v1/git/diff`, `GET /api/v1/git/commits`, `POST /api/v1/git/revert`
- `POST /api/v1/context/screen`, `POST /api/v1/glazewm/tile`
- `GET /api/v1/memories`, `POST /api/v1/memories`, `DELETE /api/v1/memories/{mem_id}`
- `GET /api/v1/credentials/status`, `POST /api/v1/credentials/{key_name}`
- `GET /api/v1/connectors/health`, `POST /api/v1/connectors/gemini_auth_window`, `POST /api/v1/connectors/antigravity/inject_hooks`, `POST /hooks/antigravity`

---

## 11. Desktop CLI & Deployment (`nolan.ps1`)

Operational lifecycle on Windows 11 is managed via `.\nolan.ps1`:
- **Lifecycle:** `launch` (1-click daemon + HUD + native window), `start`, `stop`, `status`, `shortcut`.
- **24/7 Service & Remote Access:** `install-service`, `uninstall-service`, `tunnel [cloudflared]`.
- **Security & Diagnostics:** `set-key <KEY> <VAL>`, `test`, `call-test [reason]`, `hooks`, `budget`, `mcps`, `siri`, `tile`.
- Full deployment instructions are maintained in [PRODUCTION_DEPLOYMENT_GUIDE.md](file:///c:/Users/hares/OneDrive/Desktop/CS_Projects/CustomJarvisConnector/docs/PRODUCTION_DEPLOYMENT_GUIDE.md).

---

## 12. Known Gaps & Roadmap

1. **Brand Consolidation:** Complete the transition of remaining internal `JARVIS` symbols (`jarvis.ps1`, `jarvis_local.db`, `useJarvisHudStore`, `__JARVIS_SECRET_REDACTED__`, and `design/tokens.json` metadata) to `NOLAN` or formally document dual-naming compatibility.
2. **Vector Memory Upgrade:** Migrate `episodic_memories` and `semantic_cache` from SQLite3 text storage to `sqlite-vec` or PostgreSQL 16 + `pgvector` when scaling beyond single-workstation memory sizes.
3. **Unified Verification Gate:** Maintain green CI across `services/orchestrator-daemon/tests/`, `packages/hydrogen-router/tests/`, `packages/mcp-servers/tests/`, `packages/voice-pipeline/tests/`, `packages/nolan-orb/tests/`, `apps/dia-extension/tests/`, and `apps/hud-frontend` (`tsc --noEmit` + `next build`).
