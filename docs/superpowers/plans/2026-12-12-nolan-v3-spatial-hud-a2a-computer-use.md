# N.O.L.A.N. v3.1 Spatial HUD, A2A Mesh & Hybrid Computer Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collapse N.O.L.A.N.'s 12 HUD views into 4 keyboard-first workspaces (`Mission`, `Work`, `Fleet`, `System`) with a persistent floating global layer, add a SQLite-backed Agent-to-Agent (A2A) pub/sub bus with shared blackboard artifacts and capability discovery, and add a 3-tier Windows 11 Computer Access engine with Ghost Desktop PiP, visual perimeter, time-travel undo, semantic clipboard pipe, and hardware `F12` / double-`Esc` kill switch.

**Architecture:** The plan executes in four incremental milestones matching the v3.1 rollout order: (1) Next.js 15 + Zustand HUD consolidation + Tauri v2 overlay windows (`mini-orb`, click-through `perimeter`), (2) Pydantic/TS contracts + SQLite WAL A2A bus, Blackboard Vault, Capability Registry, and Peer-Review Gate inside `services/orchestrator-daemon`, (3) Hybrid Windows 11 Computer Access (UIA -> CLI/App scripting -> Set-of-Marks Vision fallback) with Virtual Desktop #2 / RDP isolation and 2 fps PiP streaming, and (4) Thread-level Time-Travel Undo + Semantic Clipboard Pipe + full-stack verification. Every external mutation passes through `PermissionEngine` (`security/permission_engine.py`) and `SecretScrubber` (`security/secret_scrubber.py`).

**Tech Stack:** Next.js 15, React 19, TypeScript 5.7, Tailwind CSS 3.4, Zustand 5, Framer Motion 12, `@nolan/orb-core` (Three.js/R3F), Tauri v2 (Rust), FastAPI, Pydantic v2, SQLite WAL, `uiautomation` / `comtypes` / `Pillow` (Windows 11 OS access), `pytest`, `playwright`.

**Spec:** User v3.1 Architecture Request (extending [docs/PRD_v3.md](../../PRD_v3.md))

---

## Global Constraints

- **Workspace Hotkeys & Mapping:** Exactly 4 primary workspaces (`Alt+1` Mission, `Alt+2` Work, `Alt+3` Fleet, `Alt+4` System) preserving backward-compatible route aliases for all 12 legacy v2.1 routes (`overview`, `orb`, `command` -> `mission`; `projects`, `study` -> `work`; `runs`, `agents`, `autonomy` -> `fleet`; `memory`, `integrations`, `environment`, `settings` -> `system`).
- **Visual Direction:** Forged-carbon OKLCH surfaces from `design/tokens.json`, frosted liquid-glass floating panels, silver primary typography (`#F4F7FB` / `forged-carbon.50`), cobalt-blue (`#2563EB` / `#00E5FF`) for live telemetry, reddish-orange (`#FF4D1C`) reserved strictly for warnings, kill switches, Tier-2/3 gates, and active OS control. Zero pure `#000000`, zero decorative pill-badge clutter, zero blanket `transition-all`. Respect `prefers-reduced-motion`.
- **A2A Envelope & Guardrails:** Strict `A2AMessageEnvelope` (`msg_id`, `thread_id`, `from_agent`, `to_agent`, `performative`, `payload`, `guardrails`); `max_hops = 4` ceiling; cycle rejection on duplicate `(from_agent, to_agent, intent_hash)` within a `thread_id`.
- **Computer Use Safety:** Tier 0 (read/screenshot/focus) = Auto; Tier 1 (local draft typing/scroll/GlazeWM) = Soft Execute + Undo; Tier 2 (Send/Submit/Publish/Purchase/UAC) = Amber Gate + Drawer pause; Tier 3 (password managers, banking/brokerage execution, Windows Registry / `System32` deletions) = Hard Block. Hardware `F12` or rapid double-`Esc` immediately aborts input injection and triggers `POST /api/v1/abort`.
- **Verification Discipline:** All Python unit/integration tests run via `pytest` from `services/orchestrator-daemon`; frontend checks run `npm run typecheck` and `npm run build` in `apps/hud-frontend`; Tauri shell checks run `cargo check` in `apps/desktop-shell/src-tauri`.

## Review Focus

1. **Kill-switch race condition (`F12` / double-`Esc` / `/api/v1/abort` mid-input):** Input loops in `computer_use.py` must check an atomic abort event before and between every UIA/SendInput step and halt within `< 50ms` with zero trailing keystrokes/clicks. (Pinned in Task 10 & Task 11 tests.)
2. **Tier-3 hard-block bypass via case, path variants, or UI element titles:** Password managers (`1Password`, `Bitwarden`, `KeePass`, `Credential Manager`), banking/brokerage trade actions, and `HKLM`/`regedit`/`System32` deletions must return `PermissionTier.TIER_3_CRITICAL` with `hard_blocked=True`—never creating a Tier-2 approvable gate. (Pinned in Task 10 tests.)
3. **A2A cycle & hop overflow:** Duplicate `(from_agent, to_agent, intent_hash)` in the same `thread_id` or `hop_count > max_hops` (4) must reject the hop, persist an audit/escalation record, and emit `a2a.escalation` instead of looping. (Pinned in Task 8 tests.)
4. **Ghost Desktop #2 unavailable in headless/CI or single-desktop Windows hosts:** `computer_use.py` must detect whether Virtual Desktop / RDP loopback is available and degrade cleanly to `"foreground_guarded"` (or deterministic test adapter) without raising unhandled COM errors. (Pinned in Task 12 tests.)
5. **Legacy route compatibility & empty Context Drawer behavior:** Dispatching legacy route IDs (`"command"`, `"overview"`, `"agents"`, etc.) in `hudStore` must resolve cleanly to the corresponding 4-workspace ID + sub-tab, and `ContextualActionDrawer` must remain closed when `pendingGates`, `computerUse.active`, and `a2aEscalations` are all empty. (Pinned in Task 1 & Task 4 tests.)

---

## Milestone 1: 4-Workspace Spatial HUD & Persistent Global Layer

### Task 1: Design Tokens & Zustand Store Consolidation

**Files:**
- Modify: `design/tokens.json:55-106`
- Modify: `apps/hud-frontend/src/app/globals.css:5-100`
- Modify: `apps/hud-frontend/src/store/hudStore.ts:164-450`
- Test: `apps/hud-frontend/tests/hudStoreNavigation.test.ts` (Create)

**Interfaces:**
- Consumes: Existing `useJarvisHudStore` / `useNolanHudStore` in `apps/hud-frontend/src/store/hudStore.ts`
- Produces:
  - `WorkspaceId = "mission" | "work" | "fleet" | "system"`
  - `WorkspaceSubTab` union per workspace (`MissionSubTab = "orb" | "command" | "overview" | "screen"`, `WorkSubTab = "repos" | "study" | "diff"`, `FleetSubTab = "a2a" | "runs" | "agents" | "autonomy"`, `SystemSubTab = "memory" | "integrations" | "environment" | "settings"`)
  - `LEGACY_ROUTE_MAP: Record<string, { workspace: WorkspaceId; subTab?: string }>`
  - Store slices: `activeWorkspace`, `workspaceSubTabs`, `setActiveWorkspace(ws, subTab?)`, `a2aMessages`, `a2aEscalations`, `capabilities`, `computerUseState` (`active`, `mode`, `targetDesktop`, `latestFrameB64`, `fps`, `perimeterActive`), `clipboardItem`, `threadUndoHistory`, `homelabTokensPerSec`

- [ ] **Step 1: Write the failing test for 4-workspace route mapping and drawer visibility selector**

```ts
// apps/hud-frontend/tests/hudStoreNavigation.test.ts
import { describe, it, expect } from "vitest";
import { resolveWorkspaceRoute, shouldContextDrawerOpen } from "../src/store/hudStore";

describe("4-workspace navigation and drawer state", () => {
  it("maps all 12 legacy v2.1 routes into 4 workspaces with sub-tabs", () => {
    expect(resolveWorkspaceRoute("orb")).toEqual({ workspace: "mission", subTab: "orb" });
    expect(resolveWorkspaceRoute("projects")).toEqual({ workspace: "work", subTab: "repos" });
    expect(resolveWorkspaceRoute("runs")).toEqual({ workspace: "fleet", subTab: "runs" });
    expect(resolveWorkspaceRoute("settings")).toEqual({ workspace: "system", subTab: "settings" });
    expect(resolveWorkspaceRoute("fleet")).toEqual({ workspace: "fleet" });
  });

  it("opens context drawer only when gates, active computer use, or A2A escalations exist", () => {
    expect(shouldContextDrawerOpen({ pendingGates: [], computerUseActive: false, escalations: [] })).toBe(false);
    expect(shouldContextDrawerOpen({ pendingGates: [{ gate_id: "g1" }], computerUseActive: false, escalations: [] })).toBe(true);
    expect(shouldContextDrawerOpen({ pendingGates: [], computerUseActive: true, escalations: [] })).toBe(true);
    expect(shouldContextDrawerOpen({ pendingGates: [], computerUseActive: false, escalations: [{ msg_id: "a1" }] })).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run tests/hudStoreNavigation.test.ts` (from `apps/hud-frontend`, adding `vitest` devDependency if absent)
Expected: FAIL with `resolveWorkspaceRoute is not exported`

- [ ] **Step 3: Update `design/tokens.json`, `globals.css`, and `hudStore.ts`**

1. In `design/tokens.json`, add semantic liquid-glass, silver-pulse (`homelab-working`), cobalt-live, and ember-control tokens (`oklch` values; zero `#000000`).
2. In `apps/hud-frontend/src/app/globals.css`, expose CSS variables (`--surface-glass`, `--accent-silver`, `--accent-cobalt`, `--accent-ember`) and `.nolan-glass-panel` utility using `backdrop-filter: blur(18px)` without `transition-all`.
3. In `apps/hud-frontend/src/store/hudStore.ts`:
   - Export `WorkspaceId`, `LEGACY_ROUTE_MAP`, `resolveWorkspaceRoute(route: string)`, and `shouldContextDrawerOpen(...)`.
   - Keep `setActiveRoute(route)` routing through `resolveWorkspaceRoute(route)` so existing callers (`sendCommand`, `TopBar`) land cleanly on the right workspace & sub-tab.
   - Add WebSocket handlers in `initWebSocket()` for `a2a.message`, `a2a.escalation`, `computer_use.status`, `computer_use.frame`, `clipboard.captured`, and `thread.reverted`.
   - Add actions `takeOverComputerUse()`, `dispatchClipboardToHomelab(text?)`, `revertThread(threadId)`, `fetchA2AMessages(threadId?)`, `fetchCapabilities()`.

- [ ] **Step 4: Run test and typecheck to verify pass**

Run: `npx vitest run tests/hudStoreNavigation.test.ts; npm run typecheck` (from `apps/hud-frontend`)
Expected: PASS (2 tests) and zero TypeScript errors.

- [ ] **Step 5: Commit**

```bash
git add design/tokens.json apps/hud-frontend/src/app/globals.css apps/hud-frontend/src/store/hudStore.ts apps/hud-frontend/tests/hudStoreNavigation.test.ts apps/hud-frontend/package.json
git commit -m "feat(hud): consolidate tokens and zustand store for 4-workspace spatial layout"
```

---

### Task 2: 4-Workspace Navigation Shell (`TopBar`, `NavigationRail`, Bottom Live Bar & `page.tsx`)

**Files:**
- Modify: `apps/hud-frontend/src/components/shell/TopBar.tsx`
- Modify: `apps/hud-frontend/src/components/shell/NavigationRail.tsx`
- Create: `apps/hud-frontend/src/components/shell/BottomTelemetryBar.tsx`
- Modify: `apps/hud-frontend/src/app/page.tsx`

**Interfaces:**
- Consumes: `activeWorkspace`, `setActiveWorkspace`, `homelabStatus`, `homelabTokensPerSec`, `emergencyAbort`, `voiceState`, `computerUseState` from `useNolanHudStore`
- Produces: Global `Alt+1`..`Alt+4` workspace switching, `[N.O.L.A.N.] 1.Mission 2.Work 3.Fleet 4.System [HomeLab: XX tok/s]` top bar, slim 4-item icon rail, and bottom `[Mic: Live] ... [KILL SWITCH: F12]` bar with double-`Esc` / `F12` listener.

- [ ] **Step 1: Write the failing component/hotkey test**

```ts
// apps/hud-frontend/tests/workspaceHotkeys.test.ts
import { describe, it, expect } from "vitest";
import { mapAltHotkeyToWorkspace } from "../src/components/shell/NavigationRail";

describe("Workspace Alt+1..4 hotkeys", () => {
  it("maps Alt+1 through Alt+4 to Mission, Work, Fleet, System", () => {
    expect(mapAltHotkeyToWorkspace("1", true)).toBe("mission");
    expect(mapAltHotkeyToWorkspace("2", true)).toBe("work");
    expect(mapAltHotkeyToWorkspace("3", true)).toBe("fleet");
    expect(mapAltHotkeyToWorkspace("4", true)).toBe("system");
    expect(mapAltHotkeyToWorkspace("1", false)).toBeNull();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run tests/workspaceHotkeys.test.ts`
Expected: FAIL with `mapAltHotkeyToWorkspace is not defined`

- [ ] **Step 3: Refactor `NavigationRail.tsx`, `TopBar.tsx`, `BottomTelemetryBar.tsx`, and `page.tsx`**

1. Export `mapAltHotkeyToWorkspace(key: string, altKey: boolean): WorkspaceId | null` from `NavigationRail.tsx`; collapse 12 items down to the 4 workspaces (`Mission`, `Work`, `Fleet`, `System`) with `Alt+1`..`Alt+4` shortcuts and clean single-indicator dot badges only for live alerts (no pill clutter).
2. Update `TopBar.tsx` to render `[N.O.L.A.N.]`, inline workspace tabs (`1.Mission`, `2.Work`, `3.Fleet`, `4.System`), active repo badge, and `[HomeLab: {tok_s} tok/s]` telemetry indicator.
3. Create `BottomTelemetryBar.tsx` showing live mic state (`[Mic: Live]`), latest spoken/active dispatch snippet, and reddish-orange `[KILL SWITCH: F12]` button wired to `emergencyAbort()` + `F12` / rapid double-`Esc` (< 350ms) window keydown listener.
4. Update `apps/hud-frontend/src/app/page.tsx` to switch between the 4 workspace views (`MissionWorkspace`, `WorkWorkspace`, `FleetWorkspace`, `SystemWorkspace`), `ContextualActionDrawer`, persistent `NolanMiniOrb`, `SpotlightCommandBar`, `BottomTelemetryBar`, and `FilePreviewModal` / `ApprovalModal`.

- [ ] **Step 4: Run tests and typecheck**

Run: `npx vitest run tests/workspaceHotkeys.test.ts; npm run typecheck`
Expected: PASS (note: run after Task 3 creates the 4 workspace stub/full components, or export lightweight placeholders first if committing Task 2 independently).

- [ ] **Step 5: Commit**

```bash
git add apps/hud-frontend/src/components/shell/TopBar.tsx apps/hud-frontend/src/components/shell/NavigationRail.tsx apps/hud-frontend/src/components/shell/BottomTelemetryBar.tsx apps/hud-frontend/src/app/page.tsx apps/hud-frontend/tests/workspaceHotkeys.test.ts
git commit -m "feat(hud): implement 4-workspace navigation shell, top bar, and F12 kill bar"
```

---

### Task 3: Build the 4 Focused Workspaces (`Mission`, `Work`, `Fleet`, `System`)

**Files:**
- Create: `apps/hud-frontend/src/components/workspaces/MissionWorkspace.tsx`
- Create: `apps/hud-frontend/src/components/workspaces/WorkWorkspace.tsx`
- Create: `apps/hud-frontend/src/components/workspaces/FleetWorkspace.tsx`
- Create: `apps/hud-frontend/src/components/workspaces/SystemWorkspace.tsx`
- Create: `apps/hud-frontend/src/components/A2ASwimlaneTimeline.tsx`
- Modify: `apps/hud-frontend/src/components/views/ProjectsView.tsx` (fix `/api/v1/git/diff` URL and expose reusable `CodeDiffViewer` + AST preview hook)

**Interfaces:**
- Consumes: Existing views (`OrbView`, `CommandView`, `OverviewView`, `ProjectsView`, `StudyView`, `RunsView`, `AgentsView`, `AutonomyView`, `MemoryView`, `IntegrationsView`, `EnvironmentView`, `SettingsView`), `CodeDiffViewer`, `DagVisualizer`
- Produces:
  - `MissionWorkspace`: Full-bleed `@nolan/orb-core` canvas + live conversation/job stream + live "Screen/Computer Use" viewport panel when `computerUseState.active` is true (with sub-tabs `Orb | Stream | Screen | Overview`)
  - `WorkWorkspace`: Context-aware switcher for active repos (`Apexis`, `Philocracy`, `OSU Tamil Sangam`, `AetherGate`, etc.), Canvas/research split (`StudyView`), inline `CodeDiffViewer`, and AST context slice preview calling `POST /api/v1/context/slice`
  - `FleetWorkspace`: A2A Mesh & Home Lab command deck with `A2ASwimlaneTimeline` (horizontal lane per agent showing `DELEGATE | CRITIQUE | REQUEST_CONTEXT | ARTIFACT_HANDOFF | ESCALATE` without raw JSON dumps), live `DagVisualizer`, Qwen 35B thermals/queue, capability registry table, and CRON/presence hooks
  - `SystemWorkspace`: Clean sub-tabs (`Memory`, `Integrations`, `Environment`, `Settings`) wrapping existing views without duplicate bento-card clutter

- [ ] **Step 1: Write the failing unit test for `A2ASwimlaneTimeline` grouping & human-readable formatting**

```ts
// apps/hud-frontend/tests/a2aSwimlane.test.ts
import { describe, it, expect } from "vitest";
import { groupA2AMessagesByThread } from "../src/components/A2ASwimlaneTimeline";

describe("A2A swimlane grouping", () => {
  it("groups messages by thread_id and orders hops ascending", () => {
    const grouped = groupA2AMessagesByThread([
      { msg_id: "m2", thread_id: "t1", from_agent: "claude-code", to_agent: "homelab-qwen-35b", performative: "CRITIQUE", payload: { summary: "Check diff", artifact_uris: [] }, guardrails: { hop_count: 2, max_hops: 4, remaining_token_budget: 9000 }, created_at: "2026-12-12T10:02:00Z" },
      { msg_id: "m1", thread_id: "t1", from_agent: "homelab-qwen-35b", to_agent: "claude-code", performative: "ARTIFACT_HANDOFF", payload: { summary: "AST slice", artifact_uris: ["workspace://artifacts/t1/ast_slice.json"] }, guardrails: { hop_count: 1, max_hops: 4, remaining_token_budget: 12000 }, created_at: "2026-12-12T10:01:00Z" },
    ]);
    expect(grouped["t1"].map((m) => m.msg_id)).toEqual(["m1", "m2"]);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run tests/a2aSwimlane.test.ts`
Expected: FAIL with module not found.

- [ ] **Step 3: Implement `A2ASwimlaneTimeline.tsx` and the 4 workspace components**

1. Create `A2ASwimlaneTimeline.tsx` exporting `groupA2AMessagesByThread` and rendering horizontal agent lanes with concise arrow connectors, performative tags, hop counters (`2/4`), artifact chips, and a 1-click `"Revert Thread"` action (`revertThread(threadId)`).
2. Create `MissionWorkspace.tsx`: Defaults to split full-bleed `@nolan/orb-core` + live voice/job stream; automatically expands the embedded `"Screen / Computer Use"` viewport whenever `computerUseState.active` is true; keeps `CommandView` and `OverviewView` reachable via slim sub-tabs.
3. Create `WorkWorkspace.tsx`: Adds top repo pills (`Apexis`, `Philocracy`, `OSU Tamil Sangam`, `AetherGate`, plus dynamic `/api/v1/workspace/projects` items), inline `CodeDiffViewer` fed by `/api/v1/git/diff`, an `"AST Slice Preview"` pane querying `POST /api/v1/context/slice`, and `Study` sub-tab. Fix the stale `/api/v1/telemetry/git/diff` URL in `ProjectsView.tsx` to `/api/v1/git/diff`.
4. Create `FleetWorkspace.tsx`: Renders `A2ASwimlaneTimeline`, `DagVisualizer`, Home Lab Qwen 35B thermals/VRAM/queue deck, dynamic Agent Capability Registry cards, and `AutonomyView` CRON/presence hooks.
5. Create `SystemWorkspace.tsx`: Clean tabbed shell over `MemoryView`, `IntegrationsView`, `EnvironmentView`, and `SettingsView`.

- [ ] **Step 4: Run tests and typecheck**

Run: `npx vitest run tests/a2aSwimlane.test.ts; npm run typecheck`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add apps/hud-frontend/src/components/workspaces/ apps/hud-frontend/src/components/A2ASwimlaneTimeline.tsx apps/hud-frontend/src/components/views/ProjectsView.tsx apps/hud-frontend/tests/a2aSwimlane.test.ts
git commit -m "feat(hud): build Mission, Work, Fleet, and System workspaces with A2A swimlane"
```

---

### Task 4: Persistent Global Layer (`NolanMiniOrb`, `SpotlightCommandBar`, `ContextualActionDrawer`)

**Files:**
- Modify: `apps/hud-frontend/src/components/NolanMiniOrb.tsx`
- Modify: `apps/hud-frontend/src/components/SpotlightCommandBar.tsx`
- Create: `apps/hud-frontend/src/components/shell/ContextualActionDrawer.tsx`
- Modify: `apps/hud-frontend/src/components/shell/RightInspector.tsx` (re-export `ContextualActionDrawer` for compat)

**Interfaces:**
- Consumes: `orbMood`, `homelabBusy`, `pendingGates`, `computerUseState`, `a2aEscalations`, `capabilities`, `projects`, `dispatchA2AMessage` from `useNolanHudStore`
- Produces:
  - `getMiniOrbTheme({ isGatedOrComputerUse, isHomelabWorking, isListeningOrActive })` -> cobalt-blue (`#2563EB`/`#00E5FF`), silver pulse (`#E2E8F0`), or reddish-orange (`#FF4D1C`)
  - `filterSpotlightEntries(query, projects, capabilities)` supporting commands, protocols, repo switches, and direct A2A dispatches (`@<agent> <message>`) on `Ctrl+Shift+Space` (and `Ctrl+K` fallback)
  - `ContextualActionDrawer`: Auto-opens when `shouldContextDrawerOpen(...)` is true, showing Tier-2 approval cards, 2 fps Ghost Desktop PiP + `"Take Over"` button, and A2A escalation traces; auto-hides when queue is empty.

- [ ] **Step 1: Write failing tests for Mini-Orb shader color state and Spotlight fuzzy + `@agent` A2A parsing**

```ts
// apps/hud-frontend/tests/globalLayer.test.ts
import { describe, it, expect } from "vitest";
import { getMiniOrbTheme } from "../src/components/NolanMiniOrb";
import { parseSpotlightInput } from "../src/components/SpotlightCommandBar";

describe("Persistent Global Layer behavior", () => {
  it("selects cobalt, silver pulse, and reddish-orange Mini-Orb states", () => {
    expect(getMiniOrbTheme({ isGated: false, isComputerUseActive: true, isHomelabWorking: false, isListening: false }).core).toBe("#FF4D1C");
    expect(getMiniOrbTheme({ isGated: false, isComputerUseActive: false, isHomelabWorking: true, isListening: false }).core).toBe("#E2E8F0");
    expect(getMiniOrbTheme({ isGated: false, isComputerUseActive: false, isHomelabWorking: false, isListening: true }).core).toBe("#2563EB");
  });

  it("parses direct @agent A2A dispatch syntax in Spotlight", () => {
    expect(parseSpotlightInput("@homelab-qwen-35b audit telemetry broker")).toEqual({
      kind: "a2a",
      toAgent: "homelab-qwen-35b",
      message: "audit telemetry broker",
    });
    expect(parseSpotlightInput("switch repo apexis")).toEqual({ kind: "command", text: "switch repo apexis" });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run tests/globalLayer.test.ts`
Expected: FAIL with missing exports.

- [ ] **Step 3: Implement Mini-Orb states, `Ctrl+Shift+Space` Spotlight launcher, and auto-hiding `ContextualActionDrawer`**

1. Update `NolanMiniOrb.tsx`: Export `getMiniOrbTheme`, bind click to toggle/focus voice listening (and invoke Tauri `trigger_push_to_talk` if available), and dock cleanly in the bottom-right corner with frosted glass ring.
2. Update `SpotlightCommandBar.tsx`: Bind `Ctrl+Shift+Space` (plus `Ctrl+K`), fuzzy-filter across protocols, repos (`projects`), registered A2A agents (`capabilities`), and `@agent` direct A2A dispatch (`POST /api/v1/a2a/send`).
3. Create `ContextualActionDrawer.tsx`: Auto-slides open when `pendingGates.length > 0`, `computerUseState.active`, or `a2aEscalations.length > 0`; renders (a) Tier-2 Approval Gate card with `[Approve]`/`[Deny]`, (b) Live 2 fps Ghost Desktop PiP `<img>` with `"Take Over"` (`takeOverComputerUse()`) and `"Abort (F12)"`, and (c) Live A2A Trace escalation summary; collapses automatically when empty (with manual override toggle).

- [ ] **Step 4: Run tests and `npm run build`**

Run: `npx vitest run tests/globalLayer.test.ts; npm run typecheck; npm run build`
Expected: PASS and Next.js static export builds cleanly into `apps/hud-frontend/out`.

- [ ] **Step 5: Commit**

```bash
git add apps/hud-frontend/src/components/NolanMiniOrb.tsx apps/hud-frontend/src/components/SpotlightCommandBar.tsx apps/hud-frontend/src/components/shell/ContextualActionDrawer.tsx apps/hud-frontend/src/components/shell/RightInspector.tsx apps/hud-frontend/tests/globalLayer.test.ts
git commit -m "feat(hud): add floating Mini-Orb states, Ctrl+Shift+Space Spotlight, and auto-hiding Context Drawer"
```

---

### Task 5: Tauri v2 Persistent Mini-Orb Window, Click-Through Visual Perimeter & Global Hotkeys

**Files:**
- Modify: `apps/desktop-shell/src-tauri/Cargo.toml`
- Modify: `apps/desktop-shell/src-tauri/tauri.conf.json`
- Modify: `apps/desktop-shell/src-tauri/src/lib.rs`
- Create: `apps/hud-frontend/src/app/mini-orb/page.tsx`
- Create: `apps/hud-frontend/src/app/perimeter/page.tsx`

**Interfaces:**
- Consumes: Tauri v2 `WebviewWindowBuilder`, `tauri-plugin-global-shortcut`
- Produces:
  - Secondary frameless transparent always-on-top `mini-orb` window (`112x112`, bottom-right, `skipTaskbar: true`, visible even when `main` is hidden to tray)
  - Secondary click-through `perimeter` overlay window (`set_ignore_cursor_events(true)`, fullscreen transparent with 3px `#FF4D1C` border, toggled via Tauri command `set_perimeter_active(active: bool)`)
  - Global OS hotkeys: `Ctrl+Shift+Space` -> show/focus `main` and emit `shortcut:spotlight:toggle`; `F12` -> POST `http://127.0.0.1:8420/api/v1/abort` + emit `shortcut:kill_switch`

- [ ] **Step 1: Add `tauri-plugin-global-shortcut` and window routes**

1. Add `tauri-plugin-global-shortcut = "2"` and `reqwest = { version = "0.12", features = ["json"] }` (or `std::net::TcpStream` lightweight HTTP POST so zero extra TLS bloat) to `apps/desktop-shell/src-tauri/Cargo.toml`.
2. Add `mini-orb` and `perimeter` window configurations in `tauri.conf.json` (`transparent: true`, `decorations: false`, `alwaysOnTop: true`, `skipTaskbar: true`).
3. Create Next.js routes `apps/hud-frontend/src/app/mini-orb/page.tsx` (renders `<NolanMiniOrb />` synced via WS `/ws/hud`) and `apps/hud-frontend/src/app/perimeter/page.tsx` (renders `border-[3px] border-[#FF4D1C]` pointer-events-none frame).

- [ ] **Step 2: Implement Tauri commands & global shortcuts in `lib.rs`**

In `apps/desktop-shell/src-tauri/src/lib.rs`:
- Register `set_perimeter_active(app, active: bool)` calling `set_ignore_cursor_events(true)` and `show()` / `hide()` on `"perimeter"`.
- Register `toggle_mini_orb(app, visible: bool)`.
- Register global shortcuts `Ctrl+Shift+Space` (opens Spotlight) and `F12` (immediately spawns non-blocking POST to `http://127.0.0.1:8420/api/v1/abort` and emits `shortcut:kill_switch` to `main` and `mini-orb`).

- [ ] **Step 3: Verify Rust & Next.js compilation**

Run: `cargo check` (in `apps/desktop-shell/src-tauri`); `npm run build` (in `apps/hud-frontend`)
Expected: `cargo check` exits 0 with zero errors; `out/mini-orb.html` and `out/perimeter.html` generated.

- [ ] **Step 4: Commit**

```bash
git add apps/desktop-shell/src-tauri/Cargo.toml apps/desktop-shell/src-tauri/tauri.conf.json apps/desktop-shell/src-tauri/src/lib.rs apps/hud-frontend/src/app/mini-orb/page.tsx apps/hud-frontend/src/app/perimeter/page.tsx
git commit -m "feat(tauri): add persistent Mini-Orb window, click-through perimeter overlay, and global F12/Spotlight shortcuts"
```

---

## Milestone 2: A2A Message Bus, Blackboard Vault & Capability Registry

### Task 6: Shared Contracts & SQLite WAL Schema for A2A, Blackboard & Time-Travel

**Files:**
- Modify: `packages/contracts/python/contracts/schemas.py:180-311`
- Modify: `packages/contracts/typescript/src/index.ts:80-101`
- Modify: `services/orchestrator-daemon/database/schema.sql:165-171`
- Modify: `services/orchestrator-daemon/database/db.py:55-65`
- Test: `services/orchestrator-daemon/tests/test_a2a_contracts.py` (Create)

**Interfaces:**
- Produces:
  - Python & TS models: `A2APerformative` (`DELEGATE`, `CRITIQUE`, `REQUEST_CONTEXT`, `ARTIFACT_HANDOFF`, `ESCALATE`), `A2AGuardrails` (`hop_count`, `max_hops=4`, `remaining_token_budget`), `A2APayload` (`summary`, `artifact_uris`, `expected_output`, `intent_hash`), `A2AMessageEnvelope`, `AgentCapabilityManifest`, `ComputerUseAction`, `ThreadSnapshotRecord`
  - SQLite tables: `a2a_messages`, `blackboard_artifacts`, `thread_snapshots`

- [ ] **Step 1: Write the failing contract validation test**

```python
# services/orchestrator-daemon/tests/test_a2a_contracts.py
from contracts.schemas import A2AMessageEnvelope, A2APerformative, A2APayload, A2AGuardrails

def test_a2a_envelope_defaults_and_validation():
    env = A2AMessageEnvelope(
        thread_id="job_4410",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code-dev",
        performative=A2APerformative.ARTIFACT_HANDOFF,
        payload=A2APayload(
            summary="AST slice extracted",
            artifact_uris=["workspace://artifacts/job_4410/ast_slice.json"],
            expected_output="patch_diff",
        ),
    )
    assert env.msg_id.startswith("a2a_")
    assert env.guardrails.max_hops == 4
    assert env.guardrails.hop_count == 1
    assert len(env.payload.intent_hash) == 16
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_a2a_contracts.py -v`
Expected: FAIL with `ImportError: cannot import name 'A2AMessageEnvelope'`

- [ ] **Step 3: Add contracts to `schemas.py` & `index.ts`, and tables to `schema.sql` & `db.py`**

1. In `packages/contracts/python/contracts/schemas.py`, define `A2APerformative`, `A2APayload` (auto-computing deterministic SHA-256 `intent_hash[:16]` from `(summary, expected_output)` if omitted), `A2AGuardrails(hop_count=1, max_hops=4, remaining_token_budget=12000)`, `A2AMessageEnvelope`, `AgentCapabilityManifest`, `ComputerUseTier` / `ComputerUseAction`, and `ThreadSnapshotRecord`.
2. Mirror the TypeScript interfaces in `packages/contracts/typescript/src/index.ts`.
3. In `services/orchestrator-daemon/database/schema.sql`, append `CREATE TABLE IF NOT EXISTS` for `a2a_messages` (indexed on `(thread_id, created_at ASC)`), `blackboard_artifacts` (`uri` PK, `thread_id`, `artifact_type`, `file_path`, `metadata_json`, `created_at`), and `thread_snapshots` (`id` PK, `thread_id`, `repo_path`, `snapshot_json`, `reverted`, `created_at`).
4. Add helper CRUD methods on `LocalDatabase` in `database/db.py` (`save_a2a_message`, `list_a2a_messages`, `save_blackboard_artifact`, `list_blackboard_artifacts`, `save_thread_snapshot`, `get_thread_snapshots`, `mark_thread_reverted`).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest services/orchestrator-daemon/tests/test_a2a_contracts.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add packages/contracts/ services/orchestrator-daemon/database/schema.sql services/orchestrator-daemon/database/db.py services/orchestrator-daemon/tests/test_a2a_contracts.py
git commit -m "feat(contracts,db): add A2A envelope, capability manifest, blackboard, and snapshot schemas"
```

---

### Task 7: Shared Blackboard Artifact Vault & Dynamic Agent Capability Registry

**Files:**
- Create: `services/orchestrator-daemon/workspace/blackboard.py`
- Create: `services/orchestrator-daemon/neon/capability_registry.py`
- Modify: `services/orchestrator-daemon/main.py` (add `/api/v1/artifacts/blackboard`, `/api/v1/agents/capabilities`)
- Test: `services/orchestrator-daemon/tests/test_blackboard_and_registry.py` (Create)

**Interfaces:**
- Consumes: `db` (`database/db.py`), `homelab_watchdog`, `AgentCapabilityManifest`
- Produces:
  - `BlackboardVault`: `write_artifact(thread_id: str, name: str, artifact_type: str, content: Any, metadata: Optional[Dict]=None) -> Dict` returning `workspace://artifacts/<thread_id>/<name>`, `read_artifact(uri: str) -> Dict`, `list_thread_artifacts(thread_id: str) -> List[Dict]`
  - `AgentCapabilityRegistry`: `register(manifest: AgentCapabilityManifest)`, `heartbeat(agent_id: str, latency_ms: float, online: bool)`, `discover(required_skill: str, max_cost_tier: Optional[str]=None) -> List[AgentCapabilityManifest]`, `list_all() -> List[Dict]` (pre-seeded with `gemini-live`, `homelab-qwen-35b`, `claude-code`, `agy`, `dia-browser`, `computer-use`)

- [ ] **Step 1: Write failing tests for Blackboard URI round-trip and capability discovery**

```python
# services/orchestrator-daemon/tests/test_blackboard_and_registry.py
from workspace.blackboard import BlackboardVault
from neon.capability_registry import AgentCapabilityRegistry

def test_blackboard_write_and_read_uri(tmp_path):
    vault = BlackboardVault(root_dir=tmp_path)
    res = vault.write_artifact("job_4410", "ast_slice.json", "ast_slice", {"symbols": ["broker"]})
    assert res["uri"] == "workspace://artifacts/job_4410/ast_slice.json"
    loaded = vault.read_artifact(res["uri"])
    assert loaded["data"]["symbols"] == ["broker"]

def test_blackboard_rejects_path_traversal(tmp_path):
    vault = BlackboardVault(root_dir=tmp_path)
    try:
        vault.read_artifact("workspace://artifacts/../../etc/passwd")
        assert False, "Expected ValueError"
    except ValueError:
        assert True

def test_capability_registry_discovers_by_skill():
    reg = AgentCapabilityRegistry()
    matches = reg.discover("ast_coding")
    assert matches[0].agent_id in {"homelab-qwen-35b", "claude-code", "agy"}
    browser_matches = reg.discover("dom_extraction")
    assert browser_matches[0].agent_id == "dia-browser"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_blackboard_and_registry.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `blackboard.py`, `capability_registry.py`, and endpoints in `main.py`**

1. In `workspace/blackboard.py`, enforce strict sandbox resolution inside `<root>/artifacts/<thread_id>/<filename>`, persist index metadata to `blackboard_artifacts`, and support JSON, text/diff, and binary path references (e.g., screenshots, proxy video paths).
2. In `neon/capability_registry.py`, register default manifests (`gemini-live`, `homelab-qwen-35b`, `claude-code`, `agy`, `dia-browser`, `computer-use`), sync live online status/latency from `homelab_watchdog`, and sort `discover()` by `(online_status desc, cost_tier_rank asc, avg_latency_ms asc)`.
3. Expose `GET /api/v1/artifacts/blackboard/{thread_id}`, `POST /api/v1/artifacts/blackboard`, `GET /api/v1/agents/capabilities`, and `POST /api/v1/agents/capabilities/heartbeat` in `main.py`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_blackboard_and_registry.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/workspace/blackboard.py services/orchestrator-daemon/neon/capability_registry.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_blackboard_and_registry.py
git commit -m "feat(blackboard,registry): add shared artifact vault and dynamic agent capability discovery"
```

---

### Task 8: A2A Message Bus with Anti-Loop Guardrails (`a2a_bus.py`)

**Files:**
- Create: `services/orchestrator-daemon/neon/a2a_bus.py`
- Modify: `services/orchestrator-daemon/neon/__init__.py`
- Modify: `services/orchestrator-daemon/main.py` (wire `a2a_bus.bind_broadcast` + `/api/v1/a2a/send`, `/api/v1/a2a/messages`, `/api/v1/a2a/threads/{thread_id}`)
- Test: `services/orchestrator-daemon/tests/test_a2a_bus.py` (Create)

**Interfaces:**
- Consumes: `db`, `event_bus`, `A2AMessageEnvelope`, `A2APerformative`
- Produces:
  - `A2ABus`: `subscribe(agent_id: str, handler)`, `publish(envelope: A2AMessageEnvelope) -> Dict[str, Any]`, `list_messages(thread_id: Optional[str]=None, limit: int=50) -> List[Dict]`
  - Anti-loop invariants:
    - Reject if `envelope.guardrails.hop_count > envelope.guardrails.max_hops` (`max_hops` default `4`) -> record + broadcast `a2a.escalation`
    - Reject if `(thread_id, from_agent, to_agent, payload.intent_hash)` already appeared in `thread_id` -> return `{"accepted": False, "reason": "CYCLE_DETECTED"}` and broadcast `a2a.escalation`

- [ ] **Step 1: Write failing tests for pub/sub delivery, hop ceiling, and cycle detection**

```python
# services/orchestrator-daemon/tests/test_a2a_bus.py
import pytest
from contracts.schemas import A2AMessageEnvelope, A2APerformative, A2APayload, A2AGuardrails
from neon.a2a_bus import A2ABus

@pytest.mark.asyncio
async def test_a2a_bus_delivers_and_persists():
    bus = A2ABus()
    received = []
    async def handler(msg): received.append(msg.msg_id)
    bus.subscribe("claude-code", handler)

    env = A2AMessageEnvelope(
        thread_id="t_deliv_1",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Fix race condition", expected_output="patch_diff"),
    )
    res = await bus.publish(env)
    assert res["accepted"] is True
    assert env.msg_id in received

@pytest.mark.asyncio
async def test_a2a_bus_rejects_hop_ceiling_and_cycles():
    bus = A2ABus()
    over_hop = A2AMessageEnvelope(
        thread_id="t_hop_1",
        from_agent="a",
        to_agent="b",
        performative=A2APerformative.CRITIQUE,
        payload=A2APayload(summary="Loop"),
        guardrails=A2AGuardrails(hop_count=5, max_hops=4, remaining_token_budget=1000),
    )
    res_hop = await bus.publish(over_hop)
    assert res_hop["accepted"] is False
    assert res_hop["reason"] == "MAX_HOPS_EXCEEDED"

    first = A2AMessageEnvelope(
        thread_id="t_cycle_1",
        from_agent="homelab-qwen-35b",
        to_agent="claude-code",
        performative=A2APerformative.DELEGATE,
        payload=A2APayload(summary="Same intent", expected_output="patch_diff"),
    )
    dup = first.model_copy(update={"msg_id": "a2a_dup2", "guardrails": A2AGuardrails(hop_count=2, max_hops=4)})
    assert (await bus.publish(first))["accepted"] is True
    res_cycle = await bus.publish(dup)
    assert res_cycle["accepted"] is False
    assert res_cycle["reason"] == "CYCLE_DETECTED"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_a2a_bus.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'neon.a2a_bus'`

- [ ] **Step 3: Implement `services/orchestrator-daemon/neon/a2a_bus.py` and FastAPI routes**

1. Persist every accepted envelope to SQLite `a2a_messages` via `db.run(...)`.
2. Maintain per-thread cycle set `(from_agent, to_agent, intent_hash)` backed by SQLite query on cache miss so restarts preserve cycle protection.
3. Mirror accepted envelopes to `event_bus` (`a2a.message`) and HUD WebSocket (`a2a.message`), and mirror rejections to `a2a.escalation`.
4. Add `POST /api/v1/a2a/send`, `GET /api/v1/a2a/messages`, and `GET /api/v1/a2a/threads/{thread_id}` in `main.py`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_a2a_bus.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/neon/a2a_bus.py services/orchestrator-daemon/neon/__init__.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_a2a_bus.py
git commit -m "feat(a2a): implement SQLite-backed A2A pub/sub bus with hop ceiling and cycle detection"
```

---

### Task 9: Three Practical A2A Workflows & Peer-Review Gate

**Files:**
- Create: `services/orchestrator-daemon/neon/a2a_workflows.py`
- Modify: `services/orchestrator-daemon/neon/orchestrator.py`
- Modify: `services/orchestrator-daemon/engine/dag_executor.py` (invoke peer-review before creating Tier-2 gates)
- Test: `services/orchestrator-daemon/tests/test_a2a_workflows.py` (Create)

**Interfaces:**
- Consumes: `a2a_bus`, `blackboard_vault`, `capability_registry`, `AstCodeSlicer`, `dia_bridge`, `scrubber` (`SecretScrubber`)
- Produces:
  - `run_scout_builder_verifier(thread_id, repo_file, target_symbols, goal) -> Dict` (Qwen AST slice -> Blackboard URI -> `ARTIFACT_HANDOFF` to builder -> `CRITIQUE` back to Qwen)
  - `run_live_local_escalation(thread_id, job_id, url_or_goal, blocked_by_cloudflare=False) -> Dict` (Gemini Live -> Qwen -> `REQUEST_CONTEXT` to `dia-browser` on block -> `narrate_job`)
  - `peer_review_tier2_payload(thread_id, tool_name, payload) -> Dict` (runs `scrubber.scrub` + destructive-rule checks; blocks/redacts leaks via `ESCALATE` before surfacing `PermissionGateRequest`)

- [ ] **Step 1: Write failing tests for all 3 A2A workflows including secret leak catch in Peer Review Gate**

```python
# services/orchestrator-daemon/tests/test_a2a_workflows.py
import pytest
from neon.a2a_workflows import run_scout_builder_verifier, peer_review_tier2_payload

@pytest.mark.asyncio
async def test_scout_builder_verifier_writes_blackboard_and_hops(tmp_path):
    sample = tmp_path / "broker.py"
    sample.write_text("def handle_msg(x):\n    return x\n")
    res = await run_scout_builder_verifier("t_sbv_1", str(sample), ["handle_msg"], "Fix race")
    assert res["status"] == "VERIFIED"
    assert res["artifact_uri"].startswith("workspace://artifacts/t_sbv_1/")
    assert res["hops"] == 2

@pytest.mark.asyncio
async def test_peer_review_gate_catches_leaked_secret_before_drawer():
    verdict = await peer_review_tier2_payload(
        thread_id="t_pr_1",
        tool_name="git_push",
        payload={"diff": "OPENAI_KEY = 'sk-proj-abcdefghijklmnopqrstuvwxyz12345678'"},
    )
    assert verdict["approved_for_drawer"] is False
    assert verdict["redactions"] >= 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_a2a_workflows.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `neon/a2a_workflows.py` and hook Peer Review Gate into `dag_executor.py`**

1. Implement `run_scout_builder_verifier`, `run_live_local_escalation`, and `peer_review_tier2_payload` in `neon/a2a_workflows.py`, resolving agent targets via `capability_registry.discover(...)` rather than hardcoding static endpoints.
2. In `engine/dag_executor.py` (right before `permission_engine.create_gate(...)` for `TIER_2_AMBER`), run `peer_review_tier2_payload(...)`; if secrets or rule violations are detected, emit `a2a.escalation`, fail/pause cleanly with redacted preview, and avoid interrupting the user with an unsafe payload.
3. Add `POST /api/v1/a2a/workflows/scout_verify` and wire `NeonOrchestrator` to emit A2A envelopes when multi-step workflows hand off artifacts.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_a2a_workflows.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/neon/a2a_workflows.py services/orchestrator-daemon/neon/orchestrator.py services/orchestrator-daemon/engine/dag_executor.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_a2a_workflows.py
git commit -m "feat(a2a): add Scout-Builder-Verifier, Live-Local-Escalation, and Peer-Review Gate"
```

---

## Milestone 3: Hybrid Windows 11 Computer Access Engine

### Task 10: Computer Use Permission Tiers, Tier-3 Hard Blocks & Kill Switch Integration

**Files:**
- Modify: `services/orchestrator-daemon/security/permission_engine.py:16-108`
- Modify: `services/orchestrator-daemon/main.py:458-475` (`/api/v1/abort`)
- Test: `services/orchestrator-daemon/tests/test_computer_use_permissions.py` (Create)

**Interfaces:**
- Consumes: `PermissionEngine` (`security/permission_engine.py`), `PermissionTier`
- Produces:
  - `PermissionEngine.classify_computer_action(action_type: str, target_label: str = "", window_title: str = "", payload: Optional[Dict]=None) -> Dict[str, Any]` returning `{"tier": PermissionTier, "hard_blocked": bool, "reason": str}`:
    - Tier 0 (`hard_blocked=False`): `screenshot`, `uia_read`, `focus_inspect`
    - Tier 1 (`hard_blocked=False`): `type_draft`, `scroll`, `glazewm_switch`
    - Tier 2 (`hard_blocked=False`): clicks/submits matching `send`, `submit`, `publish`, `purchase`, `uac`
    - Tier 3 (`hard_blocked=True`): window/target/payload matching password managers (`1password`, `bitwarden`, `keepass`, `credential manager`), banking/brokerage execution (`robinhood`, `fidelity`, `schwab`, `wire transfer`, `place order`, `buy`, `sell` in brokerage context), or `regedit` / `hklm` / `system32` deletion
  - `PermissionEngine.resolve_gate(...)`: reject approval if `hard_blocked` / `TIER_3_CRITICAL` computer-use block
  - Global `abort_signal: asyncio.Event` (or `threading.Event`) toggled inside `POST /api/v1/abort`

- [ ] **Step 1: Write failing tests for Tier 0–3 classification and Tier-3 hard-block rejection**

```python
# services/orchestrator-daemon/tests/test_computer_use_permissions.py
from security.permission_engine import PermissionEngine
from contracts.schemas import PermissionTier

def test_computer_use_tier_mapping_and_hard_blocks():
    eng = PermissionEngine()
    assert eng.classify_computer_action("uia_read", "Save", "VS Code")["tier"] == PermissionTier.TIER_0_SAFE
    assert eng.classify_computer_action("scroll", "Body", "Docs")["tier"] == PermissionTier.TIER_1_SOFT
    assert eng.classify_computer_action("click", "Publish Post", "Dia")["tier"] == PermissionTier.TIER_2_AMBER
    assert eng.classify_computer_action("click", "Confirm Purchase", "Stripe")["tier"] == PermissionTier.TIER_2_AMBER

    pw = eng.classify_computer_action("uia_read", "Copy Password", "1Password - Vault")
    assert pw["tier"] == PermissionTier.TIER_3_CRITICAL and pw["hard_blocked"] is True

    reg = eng.classify_computer_action("cli", "Remove-Item C:\\Windows\\System32\\drivers", "PowerShell")
    assert reg["tier"] == PermissionTier.TIER_3_CRITICAL and reg["hard_blocked"] is True

    bank = eng.classify_computer_action("click", "Place Order", "Robinhood Brokerage")
    assert bank["tier"] == PermissionTier.TIER_3_CRITICAL and bank["hard_blocked"] is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_computer_use_permissions.py -v`
Expected: FAIL with `AttributeError: 'PermissionEngine' object has no attribute 'classify_computer_action'`

- [ ] **Step 3: Implement `classify_computer_action` and wire `/api/v1/abort` to `computer_use.abort()`**

1. Add `classify_computer_action` to `PermissionEngine` with normalized case-insensitive matching across `action_type`, `target_label`, `window_title`, and serialized `payload`.
2. Ensure `PermissionEngine.create_gate` marks Tier-3 computer-use blocks as rejected immediately (never queued as approvable).
3. Update `POST /api/v1/abort` in `main.py` to immediately set the `computer_use` abort event before awaiting DAG cancellation so OS input injection halts in `< 50ms`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_computer_use_permissions.py services/orchestrator-daemon/tests/test_permission_engine.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/security/permission_engine.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_computer_use_permissions.py
git commit -m "feat(security): add 4-tier Computer Use classification and Tier-3 hard blocks"
```

---

### Task 11: Hybrid 3-Tier Windows 11 Computer Access Engine (`computer_use.py`)

**Files:**
- Modify: `services/orchestrator-daemon/requirements.txt` (add `Pillow>=11.0.0`, `uiautomation>=2.0.20; sys_platform == 'win32'`)
- Create: `services/orchestrator-daemon/integrations/computer_use.py`
- Modify: `services/orchestrator-daemon/integrations/__init__.py`
- Test: `services/orchestrator-daemon/tests/test_computer_use_engine.py` (Create)

**Interfaces:**
- Consumes: `permission_engine`, `screen_capture`, `glazewm`, `git_engine`, `dia_bridge`
- Produces:
  - `HybridComputerUseEngine`:
    - `abort()` / `reset_abort()` (`threading.Event`)
    - `execute_action(action: ComputerUseAction, backend=None) -> Dict[str, Any]`
    - Layer 1 (`_try_uia_action`): Windows UIA tree read / button click / text set (`< 50ms`), returning `handled=False` if no UIA element matches
    - Layer 2 (`_try_scripting_bridge`): dispatches PowerShell / GlazeWM / Git CLI / DaVinci Resolve script hook / Dia DOM RPC without mouse movement
    - Layer 3 (`_vision_set_of_marks_fallback`): captures cropped region, draws numbered Set-of-Marks grid (`Pillow` `ImageDraw`), accepts vision target box index/coords, and sends `SendInput` (checking `abort_event` immediately before injection)

- [ ] **Step 1: Write failing tests for 3-tier fallback order, Set-of-Marks grid generation, and abort cancellation**

```python
# services/orchestrator-daemon/tests/test_computer_use_engine.py
import pytest
from integrations.computer_use import HybridComputerUseEngine, ComputerActionRequest

@pytest.mark.asyncio
async def test_prefers_uia_over_vision_and_respects_abort():
    calls = []
    class FakeBackend:
        def uia_find_and_invoke(self, target, window, action):
            calls.append("uia")
            return {"ok": True, "layer": "UIA", "latency_ms": 12.0}
        def send_input(self, x, y, action):
            calls.append("vision")
            return {"ok": True}

    engine = HybridComputerUseEngine(backend=FakeBackend())
    res = await engine.execute(ComputerActionRequest(action="click", target_label="Save", window_title="Notepad"))
    assert res["layer"] == "UIA"
    assert calls == ["uia"]

    # Kill switch prevents input injection
    engine.abort()
    aborted = await engine.execute(ComputerActionRequest(action="click", target_label="CanvasNode", window_title="Resolve"))
    assert aborted["aborted"] is True
    assert "vision" not in calls

def test_set_of_marks_grid_overlay_generates_png_and_marks():
    engine = HybridComputerUseEngine()
    som = engine.build_set_of_marks_grid(width=400, height=300, cols=4, rows=3)
    assert len(som["marks"]) == 12
    assert som["marks"][0]["id"] == 1
    assert som["image_b64"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_computer_use_engine.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `services/orchestrator-daemon/integrations/computer_use.py`**

1. Implement pluggable OS backend interface (`WindowsUiaBackend` using `uiautomation` + `ctypes.windll.user32.SendInput` on Win32, with safe non-GUI fallback when `uiautomation` or display is absent).
2. Route every `execute()` through `permission_engine.classify_computer_action(...)` first:
   - Tier 3 -> immediate `{"ok": False, "hard_blocked": True, "tier": 3}`
   - Tier 2 -> create pending gate via `permission_engine.create_gate(...)` and return `{"ok": False, "status": "WAITING_APPROVAL", "gate_id": gate.gate_id}`
   - Tier 0/1 -> try Layer 2 (if `app_bridge` specified) -> Layer 1 (UIA) -> Layer 3 (Set-of-Marks crop + `SendInput`), checking `self._abort_event.is_set()` before and after every step.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_computer_use_engine.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/requirements.txt services/orchestrator-daemon/integrations/computer_use.py services/orchestrator-daemon/integrations/__init__.py services/orchestrator-daemon/tests/test_computer_use_engine.py
git commit -m "feat(computer-use): implement 3-tier Windows UIA, scripting bridge, and Set-of-Marks engine"
```

---

### Task 12: Ghost Desktop Mode, 2 fps PiP Stream & Takeover Endpoints

**Files:**
- Modify: `services/orchestrator-daemon/integrations/computer_use.py`
- Modify: `services/orchestrator-daemon/integrations/screen_capture.py` (add `capture_region` / PiP scaled thumbnail helper)
- Modify: `services/orchestrator-daemon/main.py` (add `/api/v1/computer_use/status`, `/api/v1/computer_use/execute`, `/api/v1/computer_use/takeover`, `/api/v1/computer_use/stream`, and 2 fps background WS broadcaster `computer_use.frame`)
- Test: `services/orchestrator-daemon/tests/test_ghost_desktop_pip.py` (Create)

**Interfaces:**
- Consumes: `HybridComputerUseEngine`, `ScreenCaptureBridge`, `ConnectionManager` (`manager.broadcast`)
- Produces:
  - `GhostDesktopSession`: `mode` (`"virtual_desktop"` | `"rdp_loopback"` | `"foreground_guarded"`), `desktop_index` (2), `active: bool`, `start_session(mode?)`, `take_over()` (pauses agent control + lowers perimeter), `emit_pip_frame()` (2 fps `0.5s` interval JPEG/PNG base64 thumbnail over `computer_use.frame`)

- [ ] **Step 1: Write failing tests for Ghost Desktop fallback, 2 fps PiP frame emission, and Take Over pause**

```python
# services/orchestrator-daemon/tests/test_ghost_desktop_pip.py
import pytest
from fastapi.testclient import TestClient
from main import app
from integrations.computer_use import computer_use

client = TestClient(app)

def test_ghost_desktop_fallback_when_virtual_desktop_unavailable():
    session = computer_use.start_ghost_session(preferred_mode="virtual_desktop", probe_override=False)
    assert session["active"] is True
    assert session["mode"] == "foreground_guarded"

def test_takeover_endpoint_releases_agent_control():
    computer_use.start_ghost_session(preferred_mode="virtual_desktop", probe_override=True)
    res = client.post("/api/v1/computer_use/takeover")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["active"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_ghost_desktop_pip.py -v`
Expected: FAIL with `AttributeError` / `404`

- [ ] **Step 3: Implement Ghost Desktop session lifecycle, 2 fps PiP broadcaster, and API endpoints**

1. Add `capture_pip_frame(max_width=640)` to `screen_capture.py` returning compact JPEG/PNG base64 for 2 fps streaming.
2. Add `start_ghost_session`, `stop_ghost_session`, `take_over`, and `_pip_stream_loop()` (`await asyncio.sleep(0.5)`) to `computer_use.py`, probing Virtual Desktop #2 / RDP loopback cleanly and falling back to `"foreground_guarded"` if unavailable.
3. Broadcast `computer_use.status` (`active`, `perimeter_active`, `mode`) and `computer_use.frame` (`image_b64`, `fps: 2`) over `/ws/hud`, and expose `GET /api/v1/computer_use/status`, `POST /api/v1/computer_use/execute`, and `POST /api/v1/computer_use/takeover` in `main.py`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_ghost_desktop_pip.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/integrations/computer_use.py services/orchestrator-daemon/integrations/screen_capture.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_ghost_desktop_pip.py
git commit -m "feat(computer-use): add Ghost Desktop session, 2fps PiP stream, and Take Over control"
```

---

## Milestone 4: Companion Power Features & Full Verification

### Task 13: Agentic Time-Travel & Multi-Agent Thread Undo Stack

**Files:**
- Create: `services/orchestrator-daemon/security/time_travel.py`
- Modify: `services/orchestrator-daemon/integrations/git_engine.py` (add `create_snapshot_ref` / `restore_snapshot_ref` / temporary worktree helper)
- Modify: `services/orchestrator-daemon/main.py` (add `POST /api/v1/threads/{thread_id}/revert`, `GET /api/v1/threads/{thread_id}/snapshots`)
- Test: `services/orchestrator-daemon/tests/test_time_travel.py` (Create)

**Interfaces:**
- Consumes: `db`, `git_engine`, `permission_engine.undo_stack`
- Produces:
  - `ThreadTimeTravelManager`: `capture_file_snapshots(thread_id: str, paths: List[str], ui_actions: Optional[List[Dict]]=None) -> str`, `revert_thread(thread_id: str) -> Dict[str, Any]` (restores pre-thread file contents / deletes newly created files in reverse order, logs reverted UI actions, marks `thread_snapshots.reverted = 1`)

- [ ] **Step 1: Write failing test for multi-file thread snapshot and 1-click revert**

```python
# services/orchestrator-daemon/tests/test_time_travel.py
from security.time_travel import ThreadTimeTravelManager

def test_thread_snapshot_and_revert_restores_files(tmp_path):
    f1 = tmp_path / "app.py"
    f1.write_text("v1")
    f_new = tmp_path / "created_by_agent.py"

    mgr = ThreadTimeTravelManager()
    mgr.capture_file_snapshots("thread_99", [str(f1), str(f_new)], ui_actions=[{"action": "scroll"}])

    f1.write_text("v2_broken")
    f_new.write_text("temp")

    res = mgr.revert_thread("thread_99")
    assert res["success"] is True
    assert f1.read_text() == "v1"
    assert not f_new.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_time_travel.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `security/time_travel.py` and thread revert endpoint**

1. Snapshot each target path's pre-edit `existed` flag and UTF-8/base64 content (plus optional git stash/worktree ref when inside a git repo) into `thread_snapshots` via `db`.
2. `revert_thread(thread_id)` replays snapshots in reverse chronological order, restores original contents or unlinks files that did not exist before the thread, pushes a reversal entry to `permission_engine.undo_stack`, and broadcasts `thread.reverted`.
3. Wire `POST /api/v1/threads/{thread_id}/revert` and `GET /api/v1/threads/{thread_id}/snapshots` in `main.py`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_time_travel.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/security/time_travel.py services/orchestrator-daemon/integrations/git_engine.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_time_travel.py
git commit -m "feat(time-travel): add per-thread file/UI snapshot capture and 1-click revert"
```

---

### Task 14: Semantic Clipboard Pipe (`clipboard_pipe.py`)

**Files:**
- Create: `services/orchestrator-daemon/integrations/clipboard_pipe.py`
- Modify: `services/orchestrator-daemon/main.py` (start/stop clipboard watcher in `lifespan`, add `GET /api/v1/clipboard/latest`, `POST /api/v1/clipboard/dispatch`)
- Test: `services/orchestrator-daemon/tests/test_clipboard_pipe.py` (Create)

**Interfaces:**
- Consumes: `scrubber`, `a2a_bus`, `capability_registry`, `gemini_live_session`
- Produces:
  - `SemanticClipboardPipe`: `classify_text(text: str) -> str` (`"stack_trace" | "url" | "davinci_error" | "code" | "text"`), `ingest(text: str) -> Dict`, `latest() -> Optional[Dict]`, `dispatch_latest(target_capability: str="local_inference", instruction: str="") -> Dict` (scrubs secrets via `scrubber`, attaches clipped content, dispatches to Home Lab Qwen via `a2a_bus` / `gemini_live_session.dispatch_job`)

- [ ] **Step 1: Write failing test for semantic classification and zero-paste Home Lab dispatch**

```python
# services/orchestrator-daemon/tests/test_clipboard_pipe.py
import pytest
from integrations.clipboard_pipe import SemanticClipboardPipe

@pytest.mark.asyncio
async def test_clipboard_classification_and_dispatch():
    pipe = SemanticClipboardPipe()
    assert pipe.classify_text("Traceback (most recent call last):\n  File \"main.py\", line 10") == "stack_trace"
    assert pipe.classify_text("https://arxiv.org/abs/2501.00001") == "url"
    assert pipe.classify_text("DaVinci Resolve GPU Memory Full error code -59") == "davinci_error"

    entry = pipe.ingest("Traceback (most recent call last):\nValueError: bad token sk-abcdefghijklmnopqrstuvwxyz12345678")
    assert "__NOLAN_SECRET_REDACTED__" in entry["scrubbed_text"]
    res = await pipe.dispatch_latest(instruction="Diagnose this trace")
    assert res["success"] is True
    assert res["kind"] == "stack_trace"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest services/orchestrator-daemon/tests/test_clipboard_pipe.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `integrations/clipboard_pipe.py` and wire `lifespan` + endpoints**

1. Poll Windows clipboard safely (`native__clipboard_read` / PowerShell `Get-Clipboard` deduplicated by SHA-256 hash every 1.5s when enabled, zero polling in test mode unless `start()` is invoked).
2. Scrub secrets before storing in the bounded 10-item ring buffer (`deque(maxlen=10)`) and broadcast `clipboard.captured` over `/ws/hud`.
3. Implement `POST /api/v1/clipboard/dispatch` routing directly to `homelab-qwen-35b` (via `a2a_bus` + `gemini_live_session.dispatch_job`).

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest services/orchestrator-daemon/tests/test_clipboard_pipe.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add services/orchestrator-daemon/integrations/clipboard_pipe.py services/orchestrator-daemon/main.py services/orchestrator-daemon/tests/test_clipboard_pipe.py
git commit -m "feat(clipboard): add Semantic Clipboard Pipe with zero-paste Home Lab dispatch"
```

---

### Task 15: Full-Stack Integration Verification & Visual QA Gate

**Files:**
- Modify: `services/orchestrator-daemon/tests/test_api.py` (add smoke tests for A2A, Blackboard, Capabilities, Computer Use, Thread Revert, Clipboard endpoints)

**Interfaces:**
- Verifies all 4 milestones end-to-end with real compiler, test runner, and UI viewport checks.

- [ ] **Step 1: Add integration smoke tests to `services/orchestrator-daemon/tests/test_api.py`**

Assert `200 OK` on `/api/v1/agents/capabilities`, `/api/v1/a2a/messages`, `/api/v1/computer_use/status`, `/api/v1/clipboard/latest`, and `POST /api/v1/abort` resetting `computer_use`.

- [ ] **Step 2: Run full Python backend test suite**

Run: `pytest services/orchestrator-daemon/tests -v`
Expected: All existing + new tests pass with zero skipped assertions.

- [ ] **Step 3: Run frontend unit tests, TypeScript check, Next.js build, and Tauri check**

Run:
- `npm test` / `npx vitest run` (in `apps/hud-frontend`)
- `npm run typecheck` (in `apps/hud-frontend`)
- `npm run build` (in `apps/hud-frontend`)
- `cargo check` (in `apps/desktop-shell/src-tauri`)
Expected: All commands exit 0.

- [ ] **Step 4: Run Playwright/DevTools visual & keyboard QA across `1440px` and `390px`**

Start `hud-frontend` (`npm run dev`) and verify via Playwright / `visual-qa`:
- `Alt+1`, `Alt+2`, `Alt+3`, `Alt+4` switch workspaces cleanly; `Ctrl+Shift+Space` opens Spotlight; `F12` triggers abort banner.
- Context Drawer stays hidden when queue is empty and auto-opens on simulated Tier-2 gate or Computer Use active frame.
- Zero console errors and zero horizontal overflow at `1440x900` and `390x844`.

- [ ] **Step 5: Commit final verification updates**

```bash
git add services/orchestrator-daemon/tests/test_api.py
git commit -m "test(e2e): add integration smoke coverage for v3.1 HUD, A2A, and Computer Use"
```
