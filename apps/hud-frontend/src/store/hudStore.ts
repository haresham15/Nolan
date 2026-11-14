import { create } from "zustand";

export interface ChatMessage {
  id: string;
  sender: "USER" | "JARVIS" | "SUBAGENT";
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

interface JarvisHudState {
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
}

const API_BASE = "http://127.0.0.1:8420";
const WS_URL = "ws://127.0.0.1:8420/ws/hud";

export const useJarvisHudStore = create<JarvisHudState>((set, get) => ({
  wsConnected: false,
  spotlightOpen: false,
  mcpExplorerOpen: false,
  voiceState: "idle",
  messages: [
    {
      id: "init-1",
      sender: "JARVIS",
      text: "Online and ready, sir. All neural subsystems, MCP client pools, and local telemetry bridges are reporting nominal.",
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
  mcpServers: [],
  activeWindow: null,
  activeProtocol: null,
  sttEngine: "WISPR_FLOW",

  // Workspace & Organization Sidebar Initial State
  sidebarOpen: true,
  sidebarTab: "files",
  sidebarSearch: "",
  workspaceTree: null,
  artifactsList: [],
  taskHistory: [],
  academicCourses: [],
  smartHomeZones: [],
  activeFilePreview: null,
  expandedFolders: { apps: true, packages: true, docs: true, services: true },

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
    set({ voiceState: "thinking" });

    try {
      const res = await fetch(`${API_BASE}/api/v1/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, input_mode: inputMode }),
      });
      if (res.ok) {
        const data = await res.json();
        set({ voiceState: "speaking" });
        if (data.voice_response) {
          get().addMessage({
            id: String(Date.now() + 1),
            sender: "JARVIS",
            text: data.voice_response,
            timestamp: new Date().toLocaleTimeString(),
          });
        }
        if (data.dag) {
          get().updateDag(data.dag);
        }
        setTimeout(() => set({ voiceState: "idle" }), 2500);
      }
    } catch (err) {
      console.error("Failed to send command to daemon:", err);
      set({ voiceState: "idle" });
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
            sender: "JARVIS",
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
        set({ mcpServers: servers });
      }
    } catch (err) {
      console.error("Failed to fetch MCP servers:", err);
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
        set({ taskHistory: data.history || [] });
      }
    } catch (e) {
      console.error("Failed to fetch task history:", e);
    }
  },

  fetchAcademicCourses: async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/workspace/academic`);
      if (res.ok) {
        const data = await res.json();
        set({ academicCourses: data.courses || [] });
      }
    } catch (e) {
      console.error("Failed to fetch academic courses:", e);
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
      set({ currentDag: item.dag });
    }
  },

  initWebSocket: () => {
    let ws: WebSocket | null = null;
    const connect = () => {
      try {
        ws = new WebSocket(WS_URL);
        ws.onopen = () => {
          set({ wsConnected: true });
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
            } else if (event_type === "hydrogen.dag.initialized") {
              get().updateDag(payload);
            } else if (event_type === "hydrogen.dag.node_update") {
              get().updateDagNode(payload);
            } else if (event_type === "permission.gate.pending") {
              set((state) => ({
                pendingGates: [...state.pendingGates, payload],
              }));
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
          set({ wsConnected: false });
          setTimeout(connect, 3000);
        };
        ws.onerror = () => {
          ws?.close();
        };
      } catch (e) {
        setTimeout(connect, 3000);
      }
    };
    connect();
  },
}));
