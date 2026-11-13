# Project J.A.R.V.I.S. — Master Product Requirements Document (PRD) & Technical Specification

**Subtitle:** Just A Rather Very Intelligent System — Personal Desktop AI Orchestrator, Smart Home Hub & Multi-Agent Delegation Engine  
**Version:** 1.0.0 / 2.0 (Master Unified Spec)  
**Target Platform:** Desktop (Windows 11 Primary / Cross-Platform Tauri v2 + Next.js 15 App Router + FastAPI Local Daemon)  

---

## 1. Executive Summary & Product Vision

Project J.A.R.V.I.S. is a local-first, ultra-low-latency desktop command center and multi-agent orchestration system designed to unify all personal AI subscriptions, local developer environments, academic workflows, productivity apps, and physical smart-home ecosystems under a single cohesive persona.

Instead of switching between browser tabs, IDE panels, and mobile apps, J.A.R.V.I.S. sits at the OS level on the laptop. It listens via wake-word or global hotkey, accepts multi-modal inputs (voice, text, files, screen context), classifies and decomposes tasks through a lightweight Hydrogen Delegation Router, and dispatches work to specialized frontier models (Gemini 4 Argon, Claude, Gemini Flash on Antigravity (`agy`), Gemini Pro, and ChatGPT) and physical/software Model Context Protocol (MCP) connectors. Every state-mutating or external action is governed by a strict Tiered Permission & Guardrail Engine, while a custom J.A.R.V.I.S. Persona Engine delivers dry wit, situational awareness, and proactive voice/text briefings.

---

## 2. Core System Architecture

### 2.1 High-Level Stack

- **Desktop Shell & OS Integration:** Tauri v2 (Rust) for native system-tray residency, global keyboard shortcuts (`Alt + Space` / `Win + J`), low RAM footprint, native OS notifications, window management hooks (compatible with GlazeWM / Seelen UI), and hardware microphone/audio stream access.
- **Frontend UI:** Next.js 15 (App Router) + React 19 + Tailwind CSS + Framer Motion, featuring a modular HUD/bento workspace alongside a central conversational command stream.
- **Backend Orchestration Daemon:** FastAPI (Python 3.12+) + AsyncIO + LangGraph running locally as a background service on port `8420`, managing stateful agent graphs, MCP client pools, token budgets, and SSE/WebSocket real-time streaming to the frontend.
- **Unified Protocol Layer:** Model Context Protocol (MCP) (JSON-RPC 2.0 over Local STDIO and Streamable HTTP/SSE) acting as the standardized bridge between the orchestrator and every AI provider, local IDE, web app, and smart-home bridge.
- **Local Persistence & Memory:**
  - **PostgreSQL 16 + pgvector** (with SQLite + `sqlite-vec` fallback): Stores long-term episodic memory, conversation logs, project context, and semantic embeddings.
  - **Redis / In-Memory State Store:** Sub-millisecond session context, active task queues, and real-time device telemetry cache.
  - **OS Keyring / Windows Credential Manager:** Encrypted storage for API keys, OAuth2 refresh tokens, and Home Assistant long-lived access tokens.

---

## 3. Multi-Model Routing & The "Hydrogen" Delegation Engine

### 3.1 The Hydrogen Router (Tier-0 Triage & Task Decomposition)
To keep token usage and latency near zero for routine commands, every incoming prompt (voice transcript, text command, or uploaded file event) first hits the Hydrogen Delegation Layer:
- **Architecture:** An ultra-lightweight local or micro-cloud classifier/router (Hydrogen routing layer / quantized local SLM + deterministic semantic router).
- **Intent Classification:** Determines within `<80ms` whether the request is a simple IoT toggle, a complex multi-step engineering build, an academic assignment, a calendar/email action, or a conversational query.
- **DAG Task Decomposition:** Splits compound requests into a Directed Acyclic Graph (DAG) of parallel and sequential subtasks.
- **Token & Cost Optimization:** Strips unnecessary chat history and injects only the exact RAG/file slices needed by each downstream model so expensive frontier tokens are never wasted on boilerplate routing.

### 3.2 Specialized AI Model Routing Matrix

| Model / Platform | Assigned Role & Domain | Trigger Criteria & Workloads | Integration Mechanism |
| :--- | :--- | :--- | :--- |
| **Hydrogen (Tier-0 Router)** | Intent Triage, Prompt Compression & Sub-Agent Delegation | Every incoming user request; direct handling of simple device toggles, status checks, and timers. | Local FastAPI Router / Low-latency Classifier |
| **Gemini 4 Argon** | Master Planning, System Architecture & Deep Detailing | PRDs, system design, multi-file refactor plans, database schemas, algorithm proofs, and complex task breakdown before coding begins. | Google AI / Vertex / Antigravity Model Endpoint |
| **Claude (Sonnet / Opus)** | Primary Heavy Software Engineering & Code Generation | Full-feature implementation, complex debugging, multi-file TypeScript/Python/Rust/C++ generation, and test suite authoring. | Anthropic API / Claude Code MCP Bridge |
| **Gemini Flash (on Antigravity)** | Rapid Micro-Coding, Boilerplate & Inline Edits | Small UI tweaks, Tailwind styling fixes, regex, quick scripts, lint fixes, and fast file patches directly inside Google Antigravity IDE (`agy` CLI). | Antigravity IDE MCP Server & `agy` CLI Subprocess |
| **Gemini + ChatGPT Split** | Academic & School Assignment Engine | Coursework analysis, Canvas assignment breakdowns, essay drafting/critique, problem-set verification, and cross-checking answers. | Dual-dispatch pipeline (Gemini + OpenAI API) |

### 3.3 The Academic Split-Brain Workflow (Gemini + ChatGPT)
1. **Context Ingestion:** Fetches the assignment prompt, syllabus rubric, and reading PDFs (via Canvas MCP or file upload).
2. **Parallel Execution:**
   - **Gemini Branch:** Synthesizes long-context course readings, lecture notes, and historical/technical source material with strict factual grounding.
   - **ChatGPT Branch:** Generates structural outlines, alternative analytical angles, practice quiz verification, or stylistic naturalization passes.
3. **Cross-Verification & Synthesis:** Hydrogen compares both outputs, flags any factual or mathematical discrepancies, and presents a unified, natural, human-toned deliverable in the main interface.

### 3.4 The Engineering Hand-Off Loop (Argon -> Claude -> Gemini Flash on Antigravity)
1. **Stage 1 — Specification (Argon):** Argon inspects the repository tree and produces a rigorous technical execution plan, file-by-file change manifest, and interface contracts.
2. **Stage 2 — Core Implementation (Claude):** Claude receives Argon's spec and writes the core architectural modules, backend logic, and complex state management.
3. **Stage 3 — Fast Iteration & Polish (Gemini Flash on Antigravity):** Minor edits, prop wiring, linting, and rapid hot-fixes are delegated to Gemini Flash running on Antigravity (`agy`) to preserve Claude rate limits and maximize speed.

---

## 4. Physical & Smart Home Connectors (IoT Layer)

### 4.1 Unified Smart Home Hub Architecture
- **Google Home & Smart Lights:**
  - Connected via Home Assistant Matter Hub / Google Smart Home Local SDK and native LAN protocols (Philips Hue Bridge API, LIFX LAN, Wemo, Govee Local API, WLED).
  - Supports granular lighting states: color temperature (Kelvin 2000K–6500K), RGB hex values, brightness percentages (0–100%), and automated scene transitions.
- **iPhone & Siri Integration:**
  - **Inbound (Siri -> J.A.R.V.I.S.):** Custom iOS Shortcuts bound to Siri voice triggers (`"Hey Siri, ask Jarvis to..."`) that send HMAC-SHA256 authenticated HTTPS/Tailscale webhook payloads (voice transcript, current iOS Focus mode, battery level, or clipboard contents) directly to the laptop's FastAPI daemon.
  - **Outbound (J.A.R.V.I.S. -> iPhone):** Push notifications, actionable confirmation prompts, and Shortcut triggers via Pushcut / APNs / Home Assistant Companion App (e.g., setting iPhone alarms, toggling Focus modes, or sending links to Safari).
- **Environmental & Desk Peripherals:**
  - Smart plugs, thermostats, media playback targets (AirPlay / Chromecast / local desktop audio routing), and PC power/sleep state via Wake-on-LAN (WoL) and DDC/CI.

### 4.2 Smart Home Scene Macros
- **"Deep Code / Build Mode":** Sets desk lights to cool daylight (5000K, 80%), enables Windows/iOS Do Not Disturb, launches Antigravity IDE, and mutes non-critical notifications.
- **"Cinema / Color Grading Mode":** Dims room lights to bias-lighting 6500K at 10% (or off), switches monitor reference profile, and pauses background indexing.
- **"Night Wind-Down / Sleep Protocol":** Transitions lights to warm amber (2200K, 15%), checks tomorrow's first calendar event, confirms alarm status on iPhone, and puts non-essential displays to sleep.

---

## 5. Software & Application Connectors (MCP Ecosystem)

1. **Google Antigravity IDE (`agy`):** Direct CLI and local workspace MCP binding to read/write files, trigger Gemini Flash edits, and inspect terminal output.
2. **Git & GitHub MCP:** Branch creation, diff inspection, PR creation, commit drafting, and CI/CD deployment status monitoring (Vercel / AWS).
3. **Local Terminal & Process Manager:** Sandboxed PowerShell/WSL2 execution, Docker container status, and localhost port monitoring.
4. **Canvas LMS Connector:** Fetches upcoming assignments, due dates, announcements, syllabus files, and gradebook updates via Canvas REST API.
5. **Google Workspace MCP:** Searches and reads documents, drafts/sends emails, schedules study blocks or meetings, and exports formatted Google Docs/Sheets.
6. **Task & Project Trackers:** Syncs action items with Tempo, Notion, or local Markdown task boards.
7. **Media & Creative Apps:** Spotify / Apple Music playback control; DaVinci Resolve 20 project status hooks and render-queue completion alerts.
8. **Browser & Web Research:** Playwright / Firecrawl MCP for headless web scraping, documentation lookup, and automated form/workflow execution.

---

## 6. Multi-Modal Interaction & Frontend Interface Specification

### 6.1 Multi-Modal Input Pipeline
- **Voice Control:**
  - **Wake-Word Engine:** Local Porcupine / OpenWakeWord listening continuously for "Hey Jarvis" or "Jarvis" with `<1%` CPU usage.
  - **Push-to-Talk:** Global hotkey (`Alt + Space`) from anywhere in Windows 11.
  - **Speech-to-Text (STT):** Local GPU-accelerated Faster-Whisper (Large-v3-Turbo) or streaming Deepgram Nova-3 for sub-300ms transcription with technical vocabulary boosting (`agy`, `Argon`, `GlazeWM`, `FastAPI`, `pgvector`).
  - **VAD & Barge-In:** Silero VAD v5 allows interrupting J.A.R.V.I.S. mid-sentence, immediately halting TTS playback and pivoting context.
- **Text Control:** Spotlight-style floating Quick Command Bar (`Win + J`) for instant one-line commands over any active window, plus the full-screen/tiled main HUD.
- **File Upload & Screen Context:** Drag-and-drop multi-file ingestion and active-window OCR/screenshot capture via Windows Graphics Capture API.

### 6.2 Frontend UI Layout ("Simple, High-Utility Command Deck")
- **Center Stage:** Unified Command & Chat Stream with model badges, live diffs, and acoustic waveform.
- **Left Rail:** Active Module & Connector Dock with live status pills and routing overrides.
- **Right Rail:** Smart Home Telemetry Card, Task & Delegation DAG Card, and Permission Inbox.

---

## 7. Security, Permission Architecture & Guardrails

### 7.1 Four-Tier Permission Matrix

| Tier | Risk Level | Example Actions | Approval Mechanism |
| :--- | :--- | :--- | :--- |
| **Tier 0** | Green (Safe) | Reading files, searching Drive/Canvas, checking calendar, toggling room lights, generating plans in Argon. | **Auto-Execute:** Runs immediately; logged in activity stream. |
| **Tier 1** | Blue (Low Risk) | Creating Google Doc drafts, writing code to a feature branch or staging buffer in Antigravity, adding local tasks. | **Soft Execute + Undo:** Executes with instant 1-click "Revert / Undo" toast notification. |
| **Tier 2** | Amber (Medium-High) | Sending emails, modifying Calendar events, running install commands (`npm i`, `pip`), `git push`, overwriting uncommitted files. | **Explicit Permission Gate:** Pauses execution, presents diff/preview card, and prompts: *"Shall I proceed, sir?"* |
| **Tier 3** | Red (Critical) | Deleting files/repos (`rm -rf`), modifying cloud billing/prod databases, financial transactions, unlocking physical doors. | **Hard Border / 2FA:** Blocked by default; requires explicit typed passkey or multi-step biometric confirmation. |

### 7.2 Hard Boundary Rules
- **Path Sandboxing:** File tools strictly scoped to whitelisted project directories.
- **Secret Redaction Middleware:** Local regex/entropy scanner replaces secrets with `__JARVIS_SECRET_REDACTED__` before external API calls.
- **Emergency Kill-Switch:** `Ctrl + Shift + Esc` or voice command `"Jarvis, abort"` immediately halts all streams, subprocesses, and tool calls.

---

## 8. Persona & Communication Engine

- **Tone & Cadence:** Composed, articulate, hyper-competent, slightly dry British/transatlantic wit inspired by Paul Bettany's J.A.R.V.I.S.—never robotic, overly verbose, or sycophantic.
- **Situational Brevity:** Crisp, tactical responses during deep work; clear impact statements on Tier-2 gates.
- **TTS Engine:**
  - Primary: ElevenLabs Flash v2.5 (`<75ms` time-to-first-audio).
  - Fallback: Kokoro-82M / Piper TTS local ONNX runtime for zero-cost, instant offline speech.

---

## 9. Monorepo Structure & Local Daemon Architecture (v2.0)

```text
jarvis-core/
├── apps/
│   ├── desktop-shell/       # Tauri v2 (Rust) Windows 11 native shell
│   └── hud-frontend/        # Next.js 15 App Router / React 19 / Tailwind CSS
├── services/
│   └── orchestrator-daemon/ # Python 3.12+ / FastAPI / LangGraph backend (Port 8420)
├── packages/
│   ├── contracts/           # Shared Pydantic & TypeScript type definitions
│   ├── hydrogen-router/     # Intent classifier, semantic vector cache, DAG planner
│   ├── voice-pipeline/      # Whisper, VAD, ElevenLabs & Kokoro TTS integration
│   └── mcp-servers/         # Modular MCP servers (Antigravity, Claude, Smart Home, etc.)
└── design/
    └── tokens.json          # DTCG 3-tier design tokens & OKLCH color palette
```

---

## 10. The 12 Interactive Frontend HUD Modules

1. **Central Command & Chat Stream:** Main conversational timeline with streaming responses and routing badges.
2. **Hydrogen Live DAG Visualizer:** Interactive React Flow node graph showing real-time sub-agent execution states.
3. **AI Subscription & Token Ledger Dock:** Live latency (ms), token consumption, and manual override switches.
4. **Smart Home & Room Lighting Matrix:** Sliders for desk/room brightness, Kelvin wheel, RGB picker, and scene buttons.
5. **Antigravity & Git Sprint Monitor:** Active repo, branch, diff stats, localhost ports, and queued micro-tasks.
6. **Academic Split-Brain Comparison Deck:** Canvas rubric, side-by-side Gemini + ChatGPT outputs, and merged synthesis.
7. **Permission Gate & Security Approval Queue:** Amber/Red confirmation cards with 1-click voice/keyboard approval.
8. **Acoustic Voice Bar & Spectrogram HUD:** Reactive bottom audio visualizer for wake-word, listening, and TTS.
9. **Unified Day Ribbon:** Chronological ribbon combining Calendar, Tempo tasks, and Canvas deadlines.
10. **Creative & Media Telemetry Deck:** DaVinci Resolve render progress, Spotify/Apple Music controls, audio routing.
11. **Episodic Memory Vault:** Searchable pgvector explorer to inspect, pin, and edit stored long-term facts.
12. **System Hardware & Daemon Health Monitor:** Live CPU, RAM, GPU temperature, VRAM usage, and MCP heartbeats.

---

## 11. Database Schema (PostgreSQL 16 + pgvector)

- `sessions`: id (UUID PK), started_at, active_protocol, active_repo_path.
- `messages`: id (UUID PK), session_id (FK), sender, input_mode, text_content, attachments_json, created_at.
- `dag_executions`: id (UUID PK), message_id (FK), hydrogen_intent_json, dag_structure_json, status, execution_time_ms.
- `subagent_tasks`: id (UUID PK), dag_id (FK), node_id, model_target, tokens_in, tokens_out, latency_ms, result_summary.
- `permission_audit_log`: id (UUID PK), dag_id (FK), tier, mcp_server, tool_name, payload_preview, resolution, resolved_by, timestamp.
- `episodic_memories`: id (UUID PK), namespace, fact_text, embedding (VECTOR(1536)), confidence_score, updated_at.
- `iot_entity_cache`: entity_id (VARCHAR PK), domain, state_json, last_synced_at.

---

## 12. Local Daemon API & WebSocket Event Contracts

### 12.1 REST Endpoints (`http://127.0.0.1:8420`)
- `POST /api/v1/command` — Submit text/voice/files to Hydrogen.
- `POST /api/v1/voice/stream` — Audio stream for wake-word, STT, and TTS.
- `POST /api/v1/siri/webhook` — Inbound iPhone Siri Shortcuts.
- `POST /api/v1/permissions/{id}/resolve` — Approve or deny Tier-2/Tier-3 actions.
- `POST /api/v1/protocols/{protocol_id}/trigger` — Launch macro protocols.

### 12.2 WebSocket Channel (`ws://127.0.0.1:8420/ws/hud`)
- `hydrogen.dag.initialized` — Broadcasts task DAG & model assignments.
- `agent.token.delta` — Streams live markdown/code tokens.
- `permission.gate.pending` — Triggers approval UI card in Module 7.
- `iot.telemetry.update` — Pushes smart-home state changes.
