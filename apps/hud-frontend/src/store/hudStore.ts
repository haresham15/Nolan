import { create } from "zustand";

export interface ChatMessage {
  id: string;
  sender: "USER" | "NOLAN" | "JARVIS" | "SUBAGENT";
  text: string;
  modelBadge?: string;
  timestamp: string;
  nodeId?: string;
}

export interface DagNodeState {
  node_id: string;
  title: string;
  model_target: string;
  status: "QUEUED" | "RUNNING" | "PAUSED_AT_GATE" | "COMPLETED" | "FAILED";
  permission_tier: number;
  output_result?: string;
  latency_ms?: number;
}

export interface DagState {
  dag_id: string;
  prompt: string;
  status: string;
  nodes: DagNodeState[];
  execution_time_ms?: number;
}

export interface PermissionGate {
  gate_id: string;
  dag_id: string;
  tier: number;
  mcp_server: string;
  tool_name: string;
  payload_preview: Record<string, any>;
  explanation: string;
  created_at: string;
}

export interface LightingData {
  entity_id: string;
  name: string;
  is_on: boolean;
  brightness_pct: number;
  kelvin: number;
  rgb_hex: string;
}

export interface ModelMetric {
  name: string;
  role: string;
  latency_ms: number;
  tokens_used: number;
  status: "ONLINE" | "BUSY" | "STANDBY";
}

export interface McpServerData {
  name: string;
  status: string;
  latency_ms: number;
  tool_count: number;
  tools: string[];
}

export interface ActiveWindowData {
  title: string;
  process_name: string;
  pid: number;
  category: string;
  is_dev_environment: boolean;
  timestamp_iso: string;
}

export interface WorkspaceTreeNode {
  name: string;
  path: string;
  type: "file" | "directory";
  extension?: string;
  language?: string;
  size_bytes?: number;
  modified_iso?: string;
  git_status?: "M" | "U" | "A";
  children?: WorkspaceTreeNode[];
}

export interface ArtifactItem {
  id: string;
  title: string;
  category: string;
  path: string;
  description: string;
  badge: string;
  exists: boolean;
  size_bytes: number;
  size_formatted: string;
}

export interface DagHistoryItem {
  id: string;
  message_id?: string;
  prompt: string;
  status: string;
  execution_time_ms: number;
  created_at: string;
  dag: DagState;
  node_count: number;
}

export interface AcademicAssignment {
  id: string;
  title: string;
  due: string;
  status: string;
  artifact_path?: string;
  rubric_points: number;
  rubric_items: { name: string; points: number }[];
  split_brain_ready: boolean;
}

export interface AcademicCourseItem {
  id: string;
  code: string;
  title: string;
  instructor: string;
  term: string;
  color_hue: number;
  assignments: AcademicAssignment[];
}

export interface SmartHomeZoneItem {
  id: string;
  name: string;
  icon: string;
  active_scene: string;
  devices: any[];
}

export interface FilePreviewData {
  path: string;
  name: string;
  extension: string;
  language: string;
  size_bytes: number;
  lines: number;
  content: string;
  modified_iso: string;
}

export type ActiveRoute =
  | "overview"
  | "command"
  | "autonomy"
  | "runs"
  | "projects"
  | "study"
  | "environment"
  | "agents"
  | "memory"
  | "integrations"
  | "settings";

export interface PresenceSnapshot {
  state: "AT_DESK" | "IDLE" | "AWAY" | "DND_SLEEP";
  manual_override: string | null;
  idle_seconds: number;
  is_away: boolean;
  last_changed_at?: string;
}

export interface HookRuleItem {
  id: string;
  name: string;
  description: string;
  enabled: boolean;
  trigger_type: "CRON" | "INTERVAL" | "EVENT" | "WEBHOOK" | "PRESENCE";
  trigger_config: Record<string, any>;
  condition: Record<string, any>;
  action_type: "DAG_COMMAND" | "PROTOCOL" | "MCP_TOOL" | "NOTIFY" | "CALL_USER" | "SKILL_RUN";
  action_config: Record<string, any>;
  severity: "INFO" | "NORMAL" | "HIGH" | "CRITICAL";
  cooldown_sec: number;
  only_when_away: boolean;
  quiet_hours_bypass: boolean;
  max_tier: number;
  last_triggered_at?: string | null;
  snoozed_remaining_sec?: number;
}

export interface HookRunItem {
  id: string;
  hook_id: string;
  event_topic: string;
  status: string;
  output_summary?: string | null;
  error_text?: string | null;
  latency_ms: number;
  created_at: string;
}

export interface WatcherItem {
  name: string;
  status: string;
  last_poll_at?: string | null;
  error_count: number;
  last_error?: string | null;
  events_emitted: number;
}

export interface NotificationItem {
  id: string;
  severity: string;
  title: string;
  body: string;
  source_hook_id?: string | null;
  gate_id?: string | null;
  channels_dispatched: string[];
  ack_status: string;
  ack_by?: string | null;
  created_at: string;
}

export interface VoiceCallItem {
  id: string;
  twilio_call_sid?: string | null;
  direction: string;
  to_number: string;
  reason: string;
  status: string;
  transcript: { role: string; text: string; ts: string }[];
  tools_invoked: { tool: string; args: Record<string, any>; ts: string }[];
  started_at?: string;
  ended_at?: string | null;
  duration_sec: number;
}

export interface TokenBudgetData {
  hourly_tokens_used: number;
  hourly_token_limit: number;
  daily_tokens_used: number;
  daily_token_limit: number;
  cache_hits_today: number;
  tokens_saved_estimate: number;
  hourly_calls_placed: number;
  hourly_call_limit: number;
  degraded_mode: boolean;
}

export type CommandState =
  | "idle"
  | "classifying"
  | "planning"
  | "executing"
  | "waiting_approval"
  | "completed"
  | "failed";

export type ConnectionStatus = "CONNECTED" | "CONNECTING" | "DISCONNECTED";
export type InspectorTab = "plan" | "artifacts" | "agents" | "tools" | "context";

interface JarvisHudState {
  // Navigation & Layout
  activeRoute: ActiveRoute;
  setActiveRoute: (route: ActiveRoute) => void;
  connectionStatus: ConnectionStatus;
  commandState: CommandState;
  setCommandState: (st: CommandState) => void;
  inspectorOpen: boolean;
  toggleInspector: () => void;
  setInspectorOpen: (open: boolean) => void;
  inspectorTab: InspectorTab;
  setInspectorTab: (tab: InspectorTab) => void;
  selectedRunId: string | null;
  setSelectedRunId: (id: string | null) => void;
  approvalModalGate: PermissionGate | null;
  setApprovalModalGate: (gate: PermissionGate | null) => void;

  wsConnected: boolean;
  spotlightOpen: boolean;
  mcpExplorerOpen: boolean;
  voiceState: "idle" | "listening" | "thinking" | "speaking" | "interrupted";
  messages: ChatMessage[];
  currentDag: DagState | null;
  pendingGates: PermissionGate[];
  lighting: LightingData;
  modelMetrics: Record<string, ModelMetric>;
  mcpServers: McpServerData[];
  activeWindow: ActiveWindowData | null;
  activeProtocol: string | null;
  sttEngine: "WISPR_FLOW" | "FASTER_WHISPER";

  // Workspace & Organization Sidebar State
  sidebarOpen: boolean;
  sidebarTab: "files" | "tasks" | "artifacts" | "academic" | "zones" | "mcps";
  sidebarSearch: string;
  workspaceTree: WorkspaceTreeNode | null;
  artifactsList: ArtifactItem[];
  taskHistory: DagHistoryItem[];
  academicCourses: AcademicCourseItem[];
  smartHomeZones: SmartHomeZoneItem[];
  activeFilePreview: FilePreviewData | null;
  expandedFolders: Record<string, boolean>;

  // Actions
  setSpotlightOpen: (open: boolean) => void;
  setMcpExplorerOpen: (open: boolean) => void;
  setVoiceState: (state: "idle" | "listening" | "thinking" | "speaking" | "interrupted") => void;
  setSttEngine: (engine: "WISPR_FLOW" | "FASTER_WHISPER") => void;
  switchSttEngine: (engine: "WISPR_FLOW" | "FASTER_WHISPER") => Promise<void>;
  addMessage: (msg: ChatMessage) => void;
  updateDag: (dag: DagState) => void;
  updateDagNode: (node: DagNodeState) => void;
  setPendingGates: (gates: PermissionGate[]) => void;
  resolveGate: (gateId: string, resolution: "APPROVED" | "DENIED", passkey?: string) => Promise<void>;
  updateLighting: (data: Partial<LightingData>) => Promise<void>;
  sendCommand: (prompt: string, inputMode?: "TEXT" | "VOICE") => Promise<void>;
  triggerProtocol: (protocolId: string) => Promise<void>;
  fetchMcpServers: () => Promise<void>;
  fetchActiveWindow: () => Promise<void>;
  callMcpTool: (serverName: string, toolName: string, args: Record<string, any>) => Promise<any>;
  initWebSocket: () => void;
  emergencyAbort: () => Promise<void>;
  loadInitialData: () => Promise<void>;

  // Autonomy, Hooks, Watchers, Notifications & Voice Calls State
  presence: PresenceSnapshot;
  autonomyPaused: boolean;
  hooks: HookRuleItem[];
  hookRuns: HookRunItem[];
  watchers: WatcherItem[];
  notifications: NotificationItem[];
  voiceCalls: VoiceCallItem[];
  activeCall: VoiceCallItem | null;
  tokenBudget: TokenBudgetData;

  // Sidebar Actions
  setSidebarOpen: (open: boolean) => void;
  toggleSidebar: () => void;
  setSidebarTab: (tab: "files" | "tasks" | "artifacts" | "academic" | "zones" | "mcps") => void;
  setSidebarSearch: (query: string) => void;
  toggleFolder: (path: string) => void;
  fetchWorkspaceTree: () => Promise<void>;
  fetchArtifactsList: () => Promise<void>;
  fetchTaskHistory: () => Promise<void>;
  fetchAcademicCourses: () => Promise<void>;
  fetchSmartHomeZones: () => Promise<void>;
  openFilePreview: (path: string) => Promise<void>;
  closeFilePreview: () => void;
  selectDagFromHistory: (dagId: string) => void;

  // Autonomy Actions
  fetchAutonomyState: () => Promise<void>;
  toggleAutonomyPause: (paused: boolean) => Promise<void>;
  setPresenceMode: (state: string) => Promise<void>;
  createHook: (hook: Partial<HookRuleItem>) => Promise<boolean>;
  toggleHook: (hookId: string, enabled: boolean) => Promise<void>;
  triggerHook: (hookId: string) => Promise<void>;
  deleteHook: (hookId: string) => Promise<void>;
  ackNotification: (id: string) => Promise<void>;
  triggerVoiceCall: (reason: string) => Promise<any>;
  pollWatcher: (name: string) => Promise<void>;
}

const API_BASE = "http://127.0.0.1:8420";
const WS_URL = "ws://127.0.0.1:8420/ws/hud";

const DEFAULT_COURSES: AcademicCourseItem[] = [
  {
    id: "course-1",
    code: "CSE 3461",
    title: "Computer Networking & Architecture",
    instructor: "Dr. B. Raman",
    term: "Autumn Semester 2026",
    color_hue: 200,
    assignments: [
      {
        id: "assign-1",
        title: "Lab 3: Socket Programming & TCP Handshake",
        due: "Tomorrow, 11:59 PM",
        status: "IN_PROGRESS",
        artifact_path: "docs/academic/LAB_3.md",
        rubric_points: 100,
        rubric_items: [
          { name: "3-Way Handshake Capture & Wireshark", points: 30 },
          { name: "Sliding Window Flow Control", points: 40 },
          { name: "IEEE Documentation & Error Handling", points: 30 },
        ],
        split_brain_ready: true,
      },
    ],
  },
  {
    id: "course-2",
    code: "CSE 3901",
    title: "Project: Design, Dev & Doc of Web Applications",
    instructor: "Prof. K. Smith",
    term: "Autumn Semester 2026",
    color_hue: 150,
    assignments: [
      {
        id: "assign-2",
        title: "Sprint 4: Full Stack Architecture & REST APIs",
        due: "Friday, 5:00 PM",
        status: "NOT_STARTED",
        artifact_path: "docs/academic/SPRINT_4.md",
        rubric_points: 100,
        rubric_items: [
          { name: "Frontend State Management", points: 35 },
          { name: "Backend Endpoint Validation", points: 35 },
          { name: "Automated E2E Tests", points: 30 },
        ],
        split_brain_ready: true,
      },
    ],
  },
  {
    id: "course-3",
    code: "HIST 3270",
    title: "World War I: Global Conflict & Society",
    instructor: "Dr. E. Vance",
    term: "Autumn Semester 2026",
    color_hue: 35,
    assignments: [
      {
        id: "assign-3",
        title: "Primary Source Analysis: Battle of the Marne",
        due: "Next Monday, 11:59 PM",
        status: "IN_PROGRESS",
        artifact_path: "docs/academic/HIST_3270_ESSAY.md",
        rubric_points: 50,
        rubric_items: [
          { name: "Primary Source Citations", points: 25 },
          { name: "Historiographical Argument", points: 25 },
        ],
        split_brain_ready: true,
      },
    ],
  },
];

const DEFAULT_MCP_SERVERS: McpServerData[] = [
  {
    name: "mcp-antigravity",
    status: "CONNECTED",
    latency_ms: 12,
    tool_count: 8,
    tools: ["git_status", "git_diff", "git_commit", "read_file", "edit_file", "write_file", "run_command", "inspect_symbols"],
  },
  {
    name: "mcp-desktop-flow",
    status: "CONNECTED",
    latency_ms: 8,
    tool_count: 5,
    tools: ["get_active_window", "capture_screen_ocr", "tile_glazewm", "focus_app", "send_keystroke"],
  },
  {
    name: "mcp-canvas-lms",
    status: "CONNECTED",
    latency_ms: 45,
    tool_count: 6,
    tools: ["list_courses", "get_assignments", "get_assignment_rubric", "download_syllabus", "submit_assignment", "get_course_announcements"],
  },
  {
    name: "mcp-iot-lighting",
    status: "CONNECTED",
    latency_ms: 16,
    tool_count: 4,
    tools: ["set_brightness", "set_color_temp", "activate_scene", "get_light_state"],
  },
  {
    name: "mcp-google-workspace",
    status: "CONNECTED",
    latency_ms: 72,
    tool_count: 6,
    tools: ["create_gdoc", "read_gdoc", "append_gdoc", "list_calendar_events", "create_calendar_event", "search_drive"],
  },
  {
    name: "mcp-system-telemetry",
    status: "CONNECTED",
    latency_ms: 5,
    tool_count: 4,
    tools: ["get_cpu_gpu_metrics", "get_ram_usage", "get_wasapi_audio_devices", "set_master_volume"],
  },
  {
    name: "mcp-memory-vault",
    status: "CONNECTED",
    latency_ms: 14,
    tool_count: 5,
    tools: ["search_episodic_memory", "store_episodic_fact", "delete_fact", "query_graph_nodes", "export_vault"],
  },
  {
    name: "mcp-wispr-voice",
    status: "CONNECTED",
    latency_ms: 9,
    tool_count: 4,
    tools: ["transcribe_stream", "toggle_dictation", "set_stt_provider", "strip_filler_words"],
  },
  {
    name: "mcp-git-versioning",
    status: "CONNECTED",
    latency_ms: 18,
    tool_count: 4,
    tools: ["create_branch", "stash_changes", "revert_working_tree", "generate_release_notes"],
  },
  {
    name: "mcp-academic-splitbrain",
    status: "CONNECTED",
    latency_ms: 120,
    tool_count: 3,
    tools: ["synthesize_reading", "cross_verify_claims", "format_ieee_citations"],
  },
  {
    name: "mcp-dpapi-security",
    status: "CONNECTED",
    latency_ms: 6,
    tool_count: 4,
    tools: ["vault_audit", "request_tier3_elevation", "sign_action_token", "revoke_session"],
  },
];

const DEFAULT_TASK_HISTORY: DagHistoryItem[] = [
  {
    id: "run-9842",
    prompt: "Ingest Canvas rubric for CSE 3461 Lab 3 and cross-verify with RFC 793 TCP handshake",
    status: "COMPLETED",
    execution_time_ms: 1420,
    created_at: "Today, 8:45 PM",
    node_count: 3,
    dag: {
      dag_id: "run-9842",
      prompt: "Ingest Canvas rubric for CSE 3461 Lab 3 and cross-verify with RFC 793 TCP handshake",
      status: "COMPLETED",
      execution_time_ms: 1420,
      nodes: [
        {
          node_id: "node-1",
          title: "Download & parse Canvas assignment rubric via MCP",
          model_target: "Gemini Flash (agy)",
          status: "COMPLETED",
          permission_tier: 0,
          output_result: "Extracted 3 rubric criteria (100 total pts) from Canvas LMS.",
          latency_ms: 310,
        },
        {
          node_id: "node-2",
          title: "Dual-model synthesis: Gemini Pro citations + ChatGPT report structure",
          model_target: "Gemini Pro / ChatGPT",
          status: "COMPLETED",
          permission_tier: 0,
          output_result: "Generated 4-section report structure with IEEE citations to RFC 793.",
          latency_ms: 840,
        },
        {
          node_id: "node-3",
          title: "Export markdown deliverable to docs/academic/LAB_3.md",
          model_target: "Claude (Sonnet/Opus)",
          status: "COMPLETED",
          permission_tier: 1,
          output_result: "Written 142 lines to docs/academic/LAB_3.md. Git status clean.",
          latency_ms: 270,
        },
      ],
    },
  },
  {
    id: "run-9841",
    prompt: "Audit DPAPI keyring for unredacted credentials and verify Tier-3 passkey gate",
    status: "COMPLETED",
    execution_time_ms: 680,
    created_at: "Today, 6:15 PM",
    node_count: 2,
    dag: {
      dag_id: "run-9841",
      prompt: "Audit DPAPI keyring for unredacted credentials and verify Tier-3 passkey gate",
      status: "COMPLETED",
      execution_time_ms: 680,
      nodes: [
        {
          node_id: "node-1",
          title: "Inspect Windows DPAPI credential store for plaintext leaks",
          model_target: "Hydrogen",
          status: "COMPLETED",
          permission_tier: 0,
          output_result: "Zero unredacted API tokens found in plaintext files. Keyring secure.",
          latency_ms: 180,
        },
        {
          node_id: "node-2",
          title: "Verify Tier-3 administrative elevation policy gate",
          model_target: "Hydrogen",
          status: "COMPLETED",
          permission_tier: 3,
          output_result: "Server-authoritative passkey token validation enforced.",
          latency_ms: 500,
        },
      ],
    },
  },
  {
    id: "run-9840",
    prompt: "Start Deep Sprint protocol with GlazeWM 65/35 window tiling and 5000K daylight lighting",
    status: "COMPLETED",
    execution_time_ms: 340,
    created_at: "Today, 4:00 PM",
    node_count: 2,
    dag: {
      dag_id: "run-9840",
      prompt: "Start Deep Sprint protocol with GlazeWM 65/35 window tiling and 5000K daylight lighting",
      status: "COMPLETED",
      execution_time_ms: 340,
      nodes: [
        {
          node_id: "node-1",
          title: "Tile IDE and Terminal in 65/35 GlazeWM layout",
          model_target: "Hydrogen",
          status: "COMPLETED",
          permission_tier: 0,
          output_result: "GlazeWM IPC tiled VSCode (65%) and Terminal (35%).",
          latency_ms: 120,
        },
        {
          node_id: "node-2",
          title: "Transition desk lightbar to 5000K at 80% brightness",
          model_target: "Hydrogen",
          status: "COMPLETED",
          permission_tier: 0,
          output_result: "Matter bridge updated light.desk_lightbar to 5000K, 80%.",
          latency_ms: 220,
        },
      ],
    },
  },
];

let activeWs: WebSocket | null = null;
let wsReconnectTimeout: any = null;

export const useJarvisHudStore = create<JarvisHudState>((set, get) => ({
  activeRoute: "overview",
  connectionStatus: "CONNECTING",
  commandState: "idle",
  inspectorOpen: false,
  inspectorTab: "plan",
  selectedRunId: null,
  approvalModalGate: null,

  wsConnected: false,
  spotlightOpen: false,
  mcpExplorerOpen: false,
  voiceState: "idle",
  messages: [
    {
      id: "init-1",
      sender: "NOLAN",
      text: "Online and ready, Nunu. All neural subsystems, MCP client pools, and local telemetry bridges are reporting nominal.",
      timestamp: new Date().toLocaleTimeString(),
    },
  ],
  currentDag: null,
  pendingGates: [],
  lighting: {
    entity_id: "light.desk_lightbar",
    name: "Desk Arc Lightbar",
    is_on: true,
    brightness_pct: 85,
    kelvin: 5000,
    rgb_hex: "#38bdf8",
  },
  modelMetrics: {
    HYDROGEN: { name: "Hydrogen", role: "Tier-0 Router", latency_ms: 4.5, tokens_used: 0, status: "ONLINE" },
    ARGON: { name: "Gemini 4 Argon", role: "Master Architect", latency_ms: 115, tokens_used: 1250, status: "ONLINE" },
    CLAUDE: { name: "Claude (Sonnet/Opus)", role: "Software Engineer", latency_ms: 280, tokens_used: 3400, status: "ONLINE" },
    AGY_FLASH: { name: "Gemini Flash (agy)", role: "Micro-Coding / Polish", latency_ms: 65, tokens_used: 890, status: "ONLINE" },
    GEMINI_PRO: { name: "Gemini Pro", role: "Academic Grounding", latency_ms: 190, tokens_used: 2100, status: "STANDBY" },
    CHATGPT: { name: "ChatGPT", role: "Academic Synthesis", latency_ms: 240, tokens_used: 1800, status: "STANDBY" },
  },
  mcpServers: DEFAULT_MCP_SERVERS,
  activeWindow: null,
  activeProtocol: null,
  sttEngine: "WISPR_FLOW",

  // Workspace & Organization Sidebar Initial State
  sidebarOpen: true,
  sidebarTab: "files",
  sidebarSearch: "",
  workspaceTree: null,
  artifactsList: [],
  taskHistory: DEFAULT_TASK_HISTORY,
  academicCourses: DEFAULT_COURSES,
  smartHomeZones: [],
  activeFilePreview: null,
  expandedFolders: { apps: true, packages: true, docs: true, services: true },

  presence: { state: "AT_DESK", manual_override: null, idle_seconds: 0, is_away: false },
  autonomyPaused: false,
  hooks: [],
  hookRuns: [],
  watchers: [],
  notifications: [],
  voiceCalls: [],
  activeCall: null,
  tokenBudget: {
    hourly_tokens_used: 0,
    hourly_token_limit: 50000,
    daily_tokens_used: 0,
    daily_token_limit: 300000,
    cache_hits_today: 0,
    tokens_saved_estimate: 0,
    hourly_calls_placed: 0,
    hourly_call_limit: 3,
    degraded_mode: false,
  },

  setActiveRoute: (route) => set({ activeRoute: route }),
  setCommandState: (st) => set({ commandState: st }),
  toggleInspector: () => set((state) => ({ inspectorOpen: !state.inspectorOpen })),
  setInspectorOpen: (open) => set({ inspectorOpen: open }),
  setInspectorTab: (tab) => set({ inspectorTab: tab }),
  setSelectedRunId: (id) => set({ selectedRunId: id }),
  setApprovalModalGate: (gate) => set({ approvalModalGate: gate }),

  setSpotlightOpen: (open) => set({ spotlightOpen: open }),
  setMcpExplorerOpen: (open) => set({ mcpExplorerOpen: open }),
  setVoiceState: (state) => set({ voiceState: state }),
  setSttEngine: (engine) => set({ sttEngine: engine }),

  switchSttEngine: async (engine) => {
    set({ sttEngine: engine });
    try {
      await fetch(`${API_BASE}/api/v1/voice/provider`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ engine }),
      });
    } catch (e) {
      console.error("Failed to sync voice engine with daemon:", e);
    }
  },

  addMessage: (msg) =>
    set((state) => ({ messages: [...state.messages, msg] })),

  updateDag: (dag) => set({ currentDag: dag }),

  updateDagNode: (node) =>
    set((state) => {
      if (!state.currentDag) return {};
      const updatedNodes = state.currentDag.nodes.map((n) =>
        n.node_id === node.node_id ? { ...n, ...node } : n
      );
      return { currentDag: { ...state.currentDag, nodes: updatedNodes } };
    }),

  setPendingGates: (gates) => set({ pendingGates: gates }),

  sendCommand: async (prompt, inputMode = "TEXT") => {
    const userMsg: ChatMessage = {
      id: String(Date.now()),
      sender: "USER",
      text: prompt,
      timestamp: new Date().toLocaleTimeString(),
    };
    get().addMessage(userMsg);
    set({
      voiceState: "thinking",
      commandState: "classifying",
      activeRoute: "command", // Automatically navigate to Command view so execution is visible!
    });

    try {
      set({ commandState: "planning" });
      const res = await fetch(`${API_BASE}/api/v1/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, input_mode: inputMode }),
      });
      if (res.ok) {
        set({ commandState: "executing" });
        const data = await res.json();
        set({ voiceState: "speaking" });
        if (data.voice_response) {
          get().addMessage({
            id: String(Date.now() + 1),
            sender: "NOLAN",
            text: data.voice_response,
            timestamp: new Date().toLocaleTimeString(),
          });
        }
        if (data.dag) {
          get().updateDag(data.dag);
        }
        set({ commandState: "completed" });
        get().fetchTaskHistory();
        setTimeout(() => set({ voiceState: "idle" }), 2500);
      } else {
        set({ commandState: "failed", voiceState: "idle" });
        get().addMessage({
          id: String(Date.now() + 1),
          sender: "NOLAN",
          text: `Command execution halted with status ${res.status}.`,
          timestamp: new Date().toLocaleTimeString(),
        });
      }
    } catch (err) {
      console.error("Failed to send command to daemon:", err);
      set({ commandState: "failed", voiceState: "idle" });
      get().addMessage({
        id: String(Date.now() + 1),
        sender: "NOLAN",
        text: "Unable to reach the local orchestration daemon on port 8420. Please verify the background daemon is active.",
        timestamp: new Date().toLocaleTimeString(),
      });
    }
  },

  resolveGate: async (gateId, resolution, passkey) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/permissions/${gateId}/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          gate_id: gateId,
          resolution,
          resolved_by: "UI_CLICK",
          passkey,
        }),
      });
      if (res.ok) {
        set((state) => ({
          pendingGates: state.pendingGates.filter((g) => g.gate_id !== gateId),
        }));
      }
    } catch (err) {
      console.error("Failed to resolve gate:", err);
    }
  },

  updateLighting: async (data) => {
    const nextLighting = { ...get().lighting, ...data };
    set({ lighting: nextLighting });
    try {
      await fetch(`${API_BASE}/api/v1/telemetry/iot/lighting`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(nextLighting),
      });
    } catch (err) {
      console.error("Failed to update lighting:", err);
    }
  },

  triggerProtocol: async (protocolId) => {
    set({ activeProtocol: protocolId });
    try {
      const res = await fetch(`${API_BASE}/api/v1/protocols/${protocolId}/trigger`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.speech_summary) {
          get().addMessage({
            id: String(Date.now()),
            sender: "NOLAN",
            text: data.speech_summary,
            timestamp: new Date().toLocaleTimeString(),
          });
        }
      }
    } catch (err) {
      console.error("Failed to trigger protocol:", err);
    }
  },

  fetchMcpServers: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/mcp/servers`);
      if (res.ok) {
        const servers = await res.json();
        if (servers && servers.length > 0) {
          set({ mcpServers: servers });
        }
      }
    } catch (err) {
      console.warn("Daemon offline; using cached MCP registry");
    }
  },

  fetchActiveWindow: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/telemetry/active_window`);
      if (res.ok) {
        const data = await res.json();
        set({ activeWindow: data });
      }
    } catch (err) {
      console.error("Failed to fetch active window:", err);
    }
  },

  callMcpTool: async (serverName: string, toolName: string, args: Record<string, any>) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/mcp/${serverName}/call`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tool_name: toolName, arguments: args }),
      });
      return await res.json();
    } catch (err) {
      return { success: false, error: String(err) };
    }
  },

  setSidebarOpen: (open) => set({ sidebarOpen: open }),
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  setSidebarTab: (tab) => set({ sidebarTab: tab }),
  setSidebarSearch: (query) => set({ sidebarSearch: query }),
  toggleFolder: (path) =>
    set((state) => ({
      expandedFolders: {
        ...state.expandedFolders,
        [path]: !state.expandedFolders[path],
      },
    })),

  fetchWorkspaceTree: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/tree`);
      if (res.ok) {
        const data = await res.json();
        set({ workspaceTree: data.tree });
      }
    } catch (e) {
      console.error("Failed to fetch workspace tree:", e);
    }
  },

  fetchArtifactsList: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/artifacts`);
      if (res.ok) {
        const data = await res.json();
        set({ artifactsList: data.artifacts || [] });
      }
    } catch (e) {
      console.error("Failed to fetch artifacts list:", e);
    }
  },

  fetchTaskHistory: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/tasks/history`);
      if (res.ok) {
        const data = await res.json();
        if (data.history && data.history.length > 0) {
          set({ taskHistory: data.history });
        }
      }
    } catch (e) {
      console.warn("Daemon offline; using cached task execution history");
    }
  },

  fetchAcademicCourses: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/academic`);
      if (res.ok) {
        const data = await res.json();
        if (data.courses && data.courses.length > 0) {
          set({ academicCourses: data.courses });
        }
      }
    } catch (e) {
      console.warn("Daemon offline; using cached academic courses");
    }
  },

  fetchSmartHomeZones: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/zones`);
      if (res.ok) {
        const data = await res.json();
        set({ smartHomeZones: data.zones || [] });
      }
    } catch (e) {
      console.error("Failed to fetch smart home zones:", e);
    }
  },

  openFilePreview: async (path: string) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/file?path=${encodeURIComponent(path)}`);
      if (res.ok) {
        const data = await res.json();
        set({ activeFilePreview: data });
      }
    } catch (e) {
      console.error("Failed to open file preview:", e);
    }
  },

  closeFilePreview: () => set({ activeFilePreview: null }),

  selectDagFromHistory: (dagId: string) => {
    const item = get().taskHistory.find((h) => h.id === dagId);
    if (item && item.dag) {
      set({ currentDag: item.dag, selectedRunId: dagId });
    }
  },

  emergencyAbort: async () => {
    try {
      await fetch(`${API_BASE}/api/v1/abort`, { method: "POST" });
    } catch (e) {
      console.error("Failed to post abort to daemon:", e);
    }
    set({
      commandState: "failed",
      voiceState: "idle",
      pendingGates: [],
    });
    get().addMessage({
      id: String(Date.now()),
      sender: "JARVIS",
      text: "All active subagents and task executions have been immediately aborted, sir.",
      timestamp: new Date().toLocaleTimeString(),
    });
  },

  loadInitialData: async () => {
    await Promise.allSettled([
      get().fetchMcpServers(),
      get().fetchActiveWindow(),
      get().fetchWorkspaceTree(),
      get().fetchArtifactsList(),
      get().fetchTaskHistory(),
      get().fetchAcademicCourses(),
      get().fetchSmartHomeZones(),
      get().fetchAutonomyState(),
    ]);
  },

  fetchAutonomyState: async () => {
    try {
      const [statusRes, hooksRes, runsRes, notifRes, callsRes] = await Promise.all([
        fetch(`${API_BASE}/api/v1/autonomy/status`),
        fetch(`${API_BASE}/api/v1/hooks`),
        fetch(`${API_BASE}/api/v1/hooks/runs?limit=30`),
        fetch(`${API_BASE}/api/v1/notifications?limit=30`),
        fetch(`${API_BASE}/api/v1/voice/calls?limit=20`),
      ]);
      if (statusRes.ok) {
        const s = await statusRes.json();
        set({
          presence: s.presence || get().presence,
          autonomyPaused: Boolean(s.autonomy_paused),
          watchers: s.watchers || [],
          tokenBudget: s.token_budget || get().tokenBudget,
        });
      }
      if (hooksRes.ok) {
        const h = await hooksRes.json();
        set({ hooks: h.hooks || [] });
      }
      if (runsRes.ok) {
        const r = await runsRes.json();
        set({ hookRuns: r.runs || [] });
      }
      if (notifRes.ok) {
        const n = await notifRes.json();
        set({ notifications: n.notifications || [] });
      }
      if (callsRes.ok) {
        const c = await callsRes.json();
        set({ voiceCalls: c.calls || [] });
      }
    } catch (e) {
      console.warn("Autonomy state fetch skipped (daemon offline)");
    }
  },

  toggleAutonomyPause: async (paused: boolean) => {
    set({ autonomyPaused: paused });
    try {
      await fetch(`${API_BASE}/api/v1/autonomy/pause`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paused }),
      });
    } catch (e) {
      console.error("Failed to toggle autonomy pause:", e);
    }
  },

  setPresenceMode: async (state: string) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/autonomy/presence`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.presence) set({ presence: data.presence });
      }
    } catch (e) {
      console.error("Failed to update presence:", e);
    }
  },

  createHook: async (hook: Partial<HookRuleItem>) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/hooks`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(hook),
      });
      if (res.ok) {
        await get().fetchAutonomyState();
        return true;
      }
    } catch (e) {
      console.error("Failed to create hook:", e);
    }
    return false;
  },

  toggleHook: async (hookId: string, enabled: boolean) => {
    set((s) => ({
      hooks: s.hooks.map((h) => (h.id === hookId ? { ...h, enabled } : h)),
    }));
    try {
      await fetch(`${API_BASE}/api/v1/hooks/${hookId}/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled }),
      });
    } catch (e) {
      console.error("Failed to toggle hook:", e);
    }
  },

  triggerHook: async (hookId: string) => {
    try {
      await fetch(`${API_BASE}/api/v1/hooks/${hookId}/trigger`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason: "Manual HUD trigger" }),
      });
      await get().fetchAutonomyState();
    } catch (e) {
      console.error("Failed to trigger hook:", e);
    }
  },

  deleteHook: async (hookId: string) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/hooks/${hookId}`, { method: "DELETE" });
      if (res.ok) {
        set((s) => ({ hooks: s.hooks.filter((h) => h.id !== hookId) }));
      }
    } catch (e) {
      console.error("Failed to delete hook:", e);
    }
  },

  ackNotification: async (id: string) => {
    try {
      await fetch(`${API_BASE}/api/v1/notifications/${id}/ack`, { method: "POST" });
      set((s) => ({
        notifications: s.notifications.map((n) => (n.id === id ? { ...n, ack_status: "ACKED", ack_by: "HUD" } : n)),
      }));
    } catch (e) {
      console.error("Failed to ack notification:", e);
    }
  },

  triggerVoiceCall: async (reason: string) => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/voice/call`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason, bypass_budget: true }),
      });
      const data = await res.json();
      await get().fetchAutonomyState();
      return data;
    } catch (e) {
      return { success: false, error: String(e) };
    }
  },

  pollWatcher: async (name: string) => {
    try {
      await fetch(`${API_BASE}/api/v1/watchers/${name}/poll`, { method: "POST" });
      await get().fetchAutonomyState();
    } catch (e) {
      console.error("Failed to poll watcher:", e);
    }
  },

  initWebSocket: () => {
    if (activeWs && (activeWs.readyState === WebSocket.CONNECTING || activeWs.readyState === WebSocket.OPEN)) {
      return;
    }

    const connect = () => {
      if (wsReconnectTimeout) {
        clearTimeout(wsReconnectTimeout);
        wsReconnectTimeout = null;
      }
      set({ connectionStatus: "CONNECTING" });

      try {
        const ws = new WebSocket(WS_URL);
        activeWs = ws;

        ws.onopen = () => {
          set({ wsConnected: true, connectionStatus: "CONNECTED" });
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            const { event_type, payload } = data;
            if (event_type === "handshake.ready") {
              if (payload.lighting) set({ lighting: payload.lighting });
              if (payload.pending_gates) set({ pendingGates: payload.pending_gates });
              if (payload.mcp_servers) set({ mcpServers: payload.mcp_servers });
              if (payload.active_window) set({ activeWindow: payload.active_window });
              if (payload.presence) set({ presence: payload.presence });
              if (payload.hooks) set({ hooks: payload.hooks });
              if (payload.watchers) set({ watchers: payload.watchers });
              if (payload.token_budget) set({ tokenBudget: payload.token_budget });
              if (typeof payload.autonomy_paused === "boolean") set({ autonomyPaused: payload.autonomy_paused });
            } else if (event_type === "telemetry.active_window") {
              set({ activeWindow: payload });
            } else if (event_type === "presence.changed" || event_type === "event.presence.changed") {
              const snap = payload.state ? payload : { ...get().presence, state: payload.payload?.current || get().presence.state };
              set({ presence: snap });
            } else if (event_type === "autonomy.paused.changed") {
              set({ autonomyPaused: Boolean(payload.paused) });
            } else if (event_type === "hydrogen.budget.update") {
              set({ tokenBudget: payload });
            } else if (event_type === "notification.dispatched") {
              set((state) => ({
                notifications: [payload, ...state.notifications.filter((n) => n.id !== payload.id)].slice(0, 50),
              }));
            } else if (event_type === "call.started") {
              set((state) => ({
                activeCall: payload,
                voiceCalls: [payload, ...state.voiceCalls.filter((c) => c.id !== payload.id)].slice(0, 30),
              }));
            } else if (event_type === "call.transcript.delta") {
              set((state) => {
                if (!state.activeCall || state.activeCall.id !== payload.call_id) return {};
                return {
                  activeCall: {
                    ...state.activeCall,
                    transcript: [...state.activeCall.transcript, { role: payload.role, text: payload.text, ts: payload.ts }],
                  },
                };
              });
            } else if (event_type === "call.ended") {
              set((state) => ({
                activeCall: null,
                voiceCalls: [payload, ...state.voiceCalls.filter((c) => c.id !== payload.id)].slice(0, 30),
              }));
            } else if (event_type === "event.hook.executed") {
              const run = payload.payload || payload;
              set((state) => ({
                hookRuns: [run, ...state.hookRuns].slice(0, 40),
              }));
            } else if (event_type === "hydrogen.dag.initialized") {
              get().updateDag(payload);
              set({ commandState: "executing" });
            } else if (event_type === "hydrogen.dag.node_update") {
              get().updateDagNode(payload);
            } else if (event_type === "permission.gate.pending") {
              set((state) => ({
                pendingGates: [...state.pendingGates, payload],
                commandState: "waiting_approval",
                approvalModalGate: payload,
              }));
            } else if (event_type === "permission.gate.resolved") {
              set((state) => ({
                pendingGates: state.pendingGates.filter((g) => g.gate_id !== payload.gate_id),
                approvalModalGate: null,
                commandState: "executing",
              }));
            } else if (event_type === "agent.aborted") {
              set({
                commandState: "failed",
                voiceState: "idle",
                pendingGates: [],
                approvalModalGate: null,
              });
            } else if (event_type === "agent.token.delta") {
              get().addMessage({
                id: String(Date.now()),
                sender: "SUBAGENT",
                text: payload.content,
                modelBadge: payload.model,
                timestamp: new Date().toLocaleTimeString(),
                nodeId: payload.node_id,
              });
            } else if (event_type === "iot.telemetry.update") {
              if (payload.lighting) set({ lighting: payload.lighting });
            }
          } catch (e) {
            console.error("WS message parse error:", e);
          }
        };

        ws.onclose = () => {
          set({ wsConnected: false, connectionStatus: "DISCONNECTED" });
          if (!wsReconnectTimeout) {
            wsReconnectTimeout = setTimeout(connect, 5000);
          }
        };

        ws.onerror = () => {
          set({ wsConnected: false, connectionStatus: "DISCONNECTED" });
          ws.close();
        };
      } catch (e) {
        set({ wsConnected: false, connectionStatus: "DISCONNECTED" });
        if (!wsReconnectTimeout) {
          wsReconnectTimeout = setTimeout(connect, 5000);
        }
      }
    };

    connect();
  },
}));
