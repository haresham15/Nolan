# Project N.O.L.A.N. v3.0: Iterative Master PRD

**Subtitle:** Voice-First Gemini Live Frontal Cortex + Home Lab Qwen 35B Worker Fleet  
**Status:** Target Architecture & Roadmap (builds on [v2.1 As-Built Spec](file:///docs/PRD.md))  
**Target Stack:** Windows 11 Workstation (`@nolan/orb-core` + HUD + FastAPI Daemon `:8420`) ↔ Tailscale Mesh ↔ Home Lab Server (Docker + AetherGate + `llama.cpp`/`vLLM` Qwen 35B-class node)  

---

## Executive Overview

Project **N.O.L.A.N. v3.0** evolves the v2.1 local-only desktop orchestrator into a split-brain personal operating system:
- **Frontal Cortex (Gemini Live):** Ultra-low-latency conversational interface (listening, speaking, seeing the active window, and disambiguating intent).
- **Worker Hands (Home Lab Qwen 35B Fleet):** Executes multi-step background agent workflows at near-zero marginal token cost.

This specification preserves the existing v2.1 FastAPI daemon (`:8420`), Neon Control Plane (`NeonOrchestrator`), 4-tier Permission Engine, Dia extension, and `@nolan/orb-core` shell, layering in empirical upgrades across four buildable phases.

---

## 1. Architectural Shift: Gemini Live Brain + Local Qwen 35B Hands

### 1.1 Empirical Reality Check on "Gemini Live in Gemini Chat"
Consumer Gemini web chat (`gemini.google.com`) does not expose a native outbound webhook or local tool-calling channel from its Live voice UI. Relying on DOM scraping alone for live voice-to-action execution breaks on UI updates and adds 1.5 to 3 seconds of latency.

N.O.L.A.N. v3.0 resolves this with a **Dual-Track Live Architecture** building on two stubs already in v2.1:
1. **Primary Track (Tool-Native Voice Brain):** Gemini Multimodal Live API (`BidiGenerateContent` WebSocket) via `/api/v1/voice/ephemeral_token` and `@nolan/orb-core` Web Audio worklets (`capture-processor.js`, `playback-processor.js`). Delivers native barge-in voice, real-time screen-frame streaming, and structured `function_declarations` (`dispatch_nolan_job`, `query_job_status`, `resolve_permission_gate`) so Gemini Live converses naturally while asynchronously spawning home lab workers.
2. **Secondary Track (Zero-Cost Web Context Sync):** `gemini_web_bridge.py` + `apps/dia-extension/src/inspector/geminiInspector.ts`. Keeps long-running context synced with `gemini.google.com` threads and captures explicit `<<<NOLAN_ACTION>>>` JSON blocks when workflows are triggered from the browser rather than the native Orb.

### 1.2 Split-Brain Execution Topology

```text
[Windows 11 Workstation: Seelen UI / GlazeWM / Antigravity / Resolve 20]
  │
  ├─► @nolan/orb-core (3D Sphere + Mic/Speaker + Screen Frame Stream)
  │        ▲
  │        │ Bidirectional Audio + Tool Calls (TTFA < 600ms)
  │        ▼
  │   [Gemini Multimodal Live API]  <-- Tier-0 Frontal Cortex (Voice, Triage, Narration)
  │        │
  │        │ Tool Call: dispatch_nolan_job(intent, domain, priority)
  │        ▼
  ├─► [N.O.L.A.N. FastAPI Daemon :8420]
  │     ├── Hydrogen Router v2/v3 + AST Slicer (Intent & Cost Triage)
  │     ├── 4-Tier Permission Engine (Tier 0/1 Auto, Tier 2 Voice/HUD Gate, Tier 3 Block)
  │     ├── NeonOrchestrator (DAG Compiler + Async Job Queue)
  │     └── Escalation Fallback: Claude Code CLI / Antigravity `agy` / Cloud Pro
  │        │
  │        │ Tailscale WireGuard Mesh (mTLS)
  │        ▼
[Home Lab Server: Repurposed Desktop PC + Docker + AetherGate]
  ├── AetherGate Gateway (Go + Redis HNSW Semantic Cache)
  ├── Local Inference Engine (llama.cpp / vLLM serving Qwen 35B-class GGUF/AWQ)
  └── Dockerized Hydrogen Worker Fleet (Browser, Scraping, Media Proxy, Repo Triage, Cron)
```

---

## 2. Home Lab Qwen 35B Node: Empirical Hardware & Model Spec

Running a 35B-class model on a repurposed early-2010s desktop PC hits physical ceilings (DDR3 memory bandwidth ~20–30 GB/s, PCIe 2.0/3.0 lanes, older AVX instruction sets). To keep local delegation responsive behind Gemini Live, v3.0 defines an explicit compute tiering spec:

| Deployment Tier | Target Hardware on Home Lab | Recommended Qwen Model & Quant | Expected Speed | Best Workload Fit |
| :--- | :--- | :--- | :--- | :--- |
| **Tier A (CPU-Only Early-2010s PC)** | 32GB+ DDR3 RAM, no modern GPU | `Qwen3-30B-A3B` (MoE, 3B active) at `Q4_K_M` (~18GB RAM) via `llama.cpp` | 10–18 tok/s *(bandwidth-dependent)* | Async background scraping, PR triage, summaries, Canvas parsing |
| **Tier B (Single Budget GPU Upgrade)** | Used RTX 3060 12GB or RTX 3090 24GB in PCIe x16 slot | `Qwen3-30B-A3B` (partial/full offload) or `Qwen2.5-32B-Instruct` `Q4_K_M` (~20GB VRAM on 3090) | 35–75+ tok/s | Real-time ReAct tool loops, AST code generation, multi-worker parallel waves |
| **Tier C (Overflow / Heavy Coding)** | Cloud / Local Workstation Escalation | Antigravity (`agy`), Claude Code CLI, or Gemini Pro | Cloud speed | Complex multi-file architecture refactors, deep math proofs |

### 2.1 Hydrogen Router v3 Dispatch Rules (`packages/hydrogen-router`)
Extend `router.py` with a **Local-First Cost Policy**:
1. **Semantic Cache First:** Query AetherGate (Go/Redis HNSW vector cache on the home lab) before invoking any LLM. Cache hits return in `< 50ms` at zero tokens.
2. **Local Qwen Default (`hydrogen-local-qwen`):** Route `hydrogen-intel` (web scraping, guest discovery, doc summarization), `hydrogen-ops` (calendar, email drafts, smart home, Notion/Drive), and routine `hydrogen-dev` (test generation, diff summaries, boilerplate, Linktree/event updates) to `http://<homelab-tailscale-ip>:8080/v1`.
3. **Smart Circuit Breaker:** If the home lab node fails a `500ms` health ping (`health_watchdog.py` / `homelab_watchdog.py`), exceeds `85%` VRAM/RAM pressure, or queues `> 4` concurrent jobs, automatically degrade to cloud Flash/Pro with a HUD toast and `token_usage_ledger` tag.

---

## 3. Overloaded Personal Assistant Modules (Stack-Specific)

### 3.1 Voice-First Executive Function & Tempo Bridge
- **Conversational Brain-Dump to Structured Plan:** Speak naturally to Gemini Live (*"Nolan, I need to finish the CSE assignment, cut two Syntinuum clips, and push the Tamil Sangam event update before 8 PM"*). Gemini Live confirms verbally while Qwen 35B creates time-boxed blocks in Tempo (`TempoADHDAssist`), updates Calendar, and triggers a GlazeWM workspace layout (`DEEP_CODE` vs. `EDIT_SUITE`).
- **Frictionless Context Resumption:** Uses `window_tracker.py` and `presence.py` to save mental snapshots (active Git branch, open Dia tabs, DaVinci timeline, Tempo task). On return from `AWAY`, Nolan delivers a 10-second verbal resumption brief.

### 3.2 Creator, Podcast & Filmmaking Pipeline (`mcp-creative-media` v2)
Upgrades the existing `mcp-creative-media` bridge (`davinci_render_status`, `spotify_control`, audio switching):
- **Auto-Ingest & Home Lab Proxy Factory:** Detects SD card (Sony a6100) or iPhone 17 Pro (Apple ProRes 422 Log) transfers, offloads heavy FFmpeg proxy generation to the home lab Docker worker, and scaffolds a DaVinci Resolve 20 project folder with standard CST node-tree presets and `1.43:1` IMAX / `9:16` reel timelines.
- **Syntinuum Production Autopilot:** Voice command (*"Nolan, run guest outreach for Season 3"*) dispatches Qwen 35B on the home lab to run the guest-outreach scraper, score candidates against past episodes, pull YouTube/TikTok metrics, and stage personalized outreach drafts (Tier-1 soft execute, Tier-2 HITL before sending).

### 3.3 Multi-Repo Fleet Autopilot
- **Project-Aware Voice Dispatch:** Register core repositories (`Apexis`, `hareshmurugesan.com`, `OSU Tamil Sangam`, `Philocracy`, `Scene: Aathi Iva Yarra`, `AetherGate`) in `workspace_service.py` with per-repo `SKILL.md` SOPs.
- **Two-Stage Local-to-Frontier Coding:** Qwen 35B on the home lab handles overnight dependency checks, GitHub PR triage (`github-pr-triage` skill), Philocracy Stripe/Shippo order-status digests, and OSU Tamil Sangam `/links` or event-archiving boilerplate. Deep architectural edits prepare an AST-sliced context bundle via `ast_slicer.py` and escalate to `agy` or `claude` CLI in an isolated git worktree.

### 3.4 Academic, Research & Summer 2027 NYL Readiness Engine
- **Voice Commute Tutor:** Syncs with `mcp-academic-split` (Canvas LMS rubrics and upcoming assignments) and OSU digital pathology research notes. Triggers a `"Commute Quiz"` over Gemini Live (or Twilio/Siri Shortcut on iOS) that drills active course concepts and logs weak areas to `episodic_memories`.
- **NYC / NYL TDAV Prep Tracker:** Autonomous watcher tracking housing listings, onboarding emails, and pre-internship technical prep milestones isolated from coding views.

### 3.5 Autonomous Portfolio & Risk Sentinel (Robinhood MCP)
- **Scheduled Governance Briefings:** Integrates Tuesday governance and Friday risk-sentinel checks into `hook_engine.py` (`CRON` triggers).
- **Strict Financial Guardrails:** Qwen 35B computes portfolio drift, tax-loss harvesting candidates, and volatility fuse checks strictly as **Tier-0 Read-Only** analysis. Gemini Live delivers a 30-second verbal morning briefing; any order execution remains hard-locked behind **Tier-3 2FA / Explicit HUD Approval**.

### 3.6 Ambient Screen Copilot & Proactive Escalation
- **Live Visual Q&A:** Toggling `"Share Active Window"` on the Orb streams throttled frames (`1 fps`) from `screen_capture.py` to Gemini Live for visual debugging (*"Why is this DaVinci node clipping?"*, *"What is wrong with this Go goroutine?"*).
- **Presence-Aware Escalation Ladder:**
  - `PRESENCE == ACTIVE` (At Desk): Silent HUD toast + subtle Orb pulse.
  - `PRESENCE == AWAY` (Idle 10+ min): iOS push notification via `mcp-siri-bridge`.
  - Critical Gate / Urgent Failure: Outbound Twilio + Gemini Live phone call via `twilio_gemini_bridge.py` for verbal approval or abort.

---

## 4. Iterative Implementation Roadmap & Acceptance Criteria

### Phase 1: Gemini Live Tool-Calling Bridge + Brand Consolidation (Weeks 1–2)
**Objective:** Make Gemini Live the active voice frontend capable of spawning asynchronous daemon tasks and narrating status updates.
- **Codebase Changes:**
  - `services/orchestrator-daemon/comms/gemini_live_session.py` *(NEW)*: Manages `BidiGenerateContent` WebSocket session, registers Nolan tool declarations (`dispatch_nolan_job`, `get_job_status`, `resolve_gate`, `trigger_protocol`), and bridges audio frames to `/ws/live/audio`.
  - `packages/nolan-orb/`: Wire `capture-processor.js` / `playback-processor.js` directly to `/ws/live/audio` with reactive orb states (`LISTENING`, `THINKING`, `DISPATCHED_LOCAL`, `SPEAKING`, `AWAITING_APPROVAL`).
  - `apps/hud-frontend/`: Add a Live Job Tray to `OrbView` and `RightInspector` showing background tasks spawned during a voice conversation.
  - **Brand Cleanup:** Complete migration of `jarvis.ps1`, `jarvis_local.db`, `useJarvisHudStore`, `__JARVIS_SECRET_REDACTED__`, and `design/tokens.json` titles to `NOLAN` (retaining backward-compatible aliases for one release).
- **Acceptance Criteria:**
  - Voice-to-first-audio (TTFA) latency `< 600ms` p95 on standard broadband.
  - Barge-in interruption halts Orb playback within `< 150ms`.
  - Spoken command (*"Check my git status across Apexis and summarize"*) emits a valid `dispatch_nolan_job` payload and narrates the result without blocking conversation.

### Phase 2: Home Lab Qwen 35B Node + AetherGate Integration (Weeks 3–4)
**Objective:** Stand up the repurposed desktop PC as a resilient local worker node and shift `>= 70%` of background agent tokens off cloud APIs.
- **Codebase Changes:**
  - `infra/homelab/docker-compose.yml` *(NEW)*: Containerizes `llama-server` (or `vllm`), AetherGate (Go + Redis HNSW cache), and a stateless `nolan-worker-runner` connected via Tailscale.
  - `services/orchestrator-daemon/neon/hydrogen_runtime.py`: Add `hydrogen-local-qwen` profile targeting the home lab OpenAI-compatible API with strict JSON-schema tool-calling grammar (`response_format` / GBNF).
  - `services/orchestrator-daemon/adapters/homelab_watchdog.py` *(NEW)*: Polls home lab thermals, RAM/VRAM utilization, and queue depth every 15s; surfaces telemetry in `AgentsView` and `OverviewView`.
  - **Schema Migration (`schema.sql`):** Add `worker_node` (`LOCAL_PC`, `HOMELAB_QWEN`, `CLOUD`) and `cost_usd_saved` columns to `subagent_tasks` and `token_usage_ledger`.
- **Acceptance Criteria:**
  - Sustained local generation `>= 12 tok/s` (CPU-only MoE) or `>= 35 tok/s` (GPU offload) with `< 2%` JSON tool-call syntax failure rate.
  - Automatic failover to cloud worker in `< 2 seconds` when home lab is unreachable.
  - Verified `>= 75%` reduction in weekly cloud LLM token spend in `GET /api/v1/hydrogen/budget`.

### Phase 3: High-Impact Personal Assistant Modules (Weeks 5–7)
**Objective:** Overload N.O.L.A.N. with domain-specific MCPs and hooks tailored to the active daily stack.
- **Codebase Changes:**
  - `packages/mcp-servers/` (Tempo bridge): Bidirectional task sync with Tempo (`TempoADHDAssist`) and focus-session triggers.
  - `packages/mcp-servers/mcp_bridges/creative_media.py`: Add FFmpeg home-lab proxy job dispatcher, DaVinci Resolve 20 project scaffolder, and Syntinuum guest-scraper + metrics aggregator.
  - `services/orchestrator-daemon/skills/`: Add `SKILL.md` playbooks for `syntinuum-outreach`, `tamil-sangam-release`, `davinci-ingest`, `commute-quiz`, and `portfolio-sentinel`.
  - `apps/hud-frontend/src/components/views/`: Add Home Lab Queue & Thermal widget to `OverviewView` and a `"Voice Job Feed"` to `RunsView`.
- **Acceptance Criteria:**
  - End-to-end voice command to Syntinuum outreach draft completes on home lab in `< 90 seconds` with Tier-2 HITL pause before any email leaves draft status.
  - Media ingest watcher detects new ProRes/a6100 footage and queues home-lab proxy encoding within `10 seconds` of folder drop.

### Phase 4: Vector Memory Upgrade, Ambient Vision & Hardening (Weeks 8+)
**Objective:** Replace text-only SQLite memory with semantic recall and harden remote voice approvals.
- **Codebase Changes:**
  - **Memory Upgrade:** Migrate `episodic_memories` and `semantic_cache` to `sqlite-vec` (local) or PostgreSQL 16 + `pgvector` hosted on the home lab.
  - **Ambient Screen Stream:** Add `1 fps` differential frame capture (`screen_capture.py`) gated by an explicit HUD privacy toggle.
  - **Voice HITL Security:** Require 1-click HUD approval or a spoken rotating 4-digit confirmation PIN for Tier-2 gates triggered while `AWAY`; keep Tier-3 actions strictly blocked from voice-only approval.
- **Acceptance Criteria:**
  - Semantic memory retrieval `recall@5 >= 90%` across `500+` episodic entries in `< 80ms`.
  - Zero Tier-3 policy violations across security regression tests (`services/orchestrator-daemon/tests/`).

---

## 5. New API Contracts & Event Telemetry (`http://127.0.0.1:8420`)

| Endpoint / Channel | Method | Purpose |
| :--- | :--- | :--- |
| `/ws/live/audio` | WebSocket | Bidirectional PCM audio + optional `1 fps` screen frames between `@nolan/orb-core` and Gemini Live. |
| `/api/v1/live/dispatch` | `POST` | Internal tool-call receiver invoked by Gemini Live to enqueue async DAGs onto the Neon Control Plane. |
| `/api/v1/homelab/status` | `GET` | Returns home lab Tailscale latency, active Qwen model, VRAM/RAM %, queue depth, and AetherGate cache hit rate. |
| `/api/v1/homelab/routing` | `POST` | Live toggle between `LOCAL_FIRST`, `HYBRID_BALANCED`, and `CLOUD_ONLY` dispatch policies. |
| `/api/v1/jobs/{job_id}/narrate` | `POST` | Pushes a concise completion summary from a finished Qwen worker back into the active Gemini Live session. |

---

## 6. Verification & Telemetry Dashboard KPIs

Tracked in `AgentsView` and `RunsView`:
1. **Voice Turnaround Latency (TTFA):** `< 600ms` (Gemini Live acknowledges dispatch immediately and speaks results asynchronously).
2. **Local Offload Ratio:** `>= 75%` of `subagent_tasks` completed on `HOMELAB_QWEN` vs. Cloud.
3. **AetherGate Cache Hit Rate:** `>= 25%` after Week 2 for repeated triage/lookup prompts.
4. **Tool-Call Reliability:** `>= 97%` first-pass valid JSON schema rate from Qwen 35B workers via grammar-constrained decoding.
5. **HITL Friction Score:** Ratio of Tier-2 approvals granted vs. cancelled/reverted to tune safe graduation to Tier-1 soft-execute with 1-click undo.
