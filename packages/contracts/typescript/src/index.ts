export enum PermissionTier {
  TIER_0_SAFE = 0,
  TIER_1_SOFT = 1,
  TIER_2_AMBER = 2,
  TIER_3_CRITICAL = 3,
}

export enum PermissionResolution {
  AUTO = "AUTO",
  PENDING = "PENDING",
  APPROVED = "APPROVED",
  DENIED = "DENIED",
  REVERTED = "REVERTED",
}

export enum ModelTarget {
  HYDROGEN = "HYDROGEN",
  ARGON = "ARGON",
  CLAUDE = "CLAUDE",
  AGY_FLASH = "AGY_FLASH",
  GEMINI_PRO = "GEMINI_PRO",
  CHATGPT = "CHATGPT",
}

export enum InputMode {
  VOICE = "VOICE",
  TEXT = "TEXT",
  FILE = "FILE",
  SIRI = "SIRI",
}

export enum NodeStatus {
  QUEUED = "QUEUED",
  RUNNING = "RUNNING",
  PAUSED_AT_GATE = "PAUSED_AT_GATE",
  COMPLETED = "COMPLETED",
  FAILED = "FAILED",
}

export enum ProtocolId {
  MORNING_BOOT = "PROTOCOL_01_MORNING_BOOT",
  DEEP_SPRINT = "PROTOCOL_02_DEEP_SPRINT",
  ACADEMIC_ATTACK = "PROTOCOL_03_ACADEMIC_ATTACK",
  PRE_CLASS_ALERT = "PROTOCOL_04_PRE_CLASS_ALERT",
  DAVINCI_BUILD_WATCH = "PROTOCOL_05_DAVINCI_BUILD_WATCH",
  SIRI_DESK_PREWARM = "PROTOCOL_06_SIRI_DESK_PREWARM",
  CONTEXT_SWITCH = "PROTOCOL_07_CONTEXT_SWITCH",
  NIGHT_SHUTDOWN = "PROTOCOL_08_NIGHT_SHUTDOWN",
}

export interface DagTaskNode {
  node_id: string;
  title: string;
  model_target: ModelTarget;
  dependencies: string[];
  status: NodeStatus;
  permission_tier: PermissionTier;
  input_payload: Record<string, any>;
  output_result?: string;
  latency_ms?: number;
  tokens_in?: number;
  tokens_out?: number;
}

export interface DagExecutionGraph {
  dag_id: string;
  session_id: string;
  prompt: string;
  nodes: DagTaskNode[];
  active_node_id?: string;
  status: NodeStatus;
  execution_time_ms?: number;
}

export interface PermissionGateRequest {
  gate_id: string;
  dag_id: string;
  tier: PermissionTier;
  mcp_server: string;
  tool_name: string;
  payload_preview: Record<string, any>;
  affected_paths: string[];
  diff_patch?: string;
  explanation: string;
  created_at: string;
}

export interface LightingState {
  entity_id: string;
  name: string;
  is_on: boolean;
  brightness_pct: number;
  kelvin: number;
  rgb_hex?: string;
}

export interface WebSocketEvent<T = any> {
  event_type: string;
  timestamp: string;
  payload: T;
}

export enum A2APerformative {
  DELEGATE = "DELEGATE",
  CRITIQUE = "CRITIQUE",
  REQUEST_CONTEXT = "REQUEST_CONTEXT",
  ARTIFACT_HANDOFF = "ARTIFACT_HANDOFF",
  ESCALATE = "ESCALATE",
}

export interface A2AGuardrails {
  hop_count: number;
  max_hops: number;
  remaining_token_budget: number;
}

export interface A2APayload {
  summary: string;
  artifact_uris: string[];
  expected_output: string;
  intent_hash: string;
}

export interface A2AMessageEnvelope {
  msg_id: string;
  thread_id: string;
  from_agent: string;
  to_agent: string;
  performative: A2APerformative;
  payload: A2APayload;
  guardrails: A2AGuardrails;
  timestamp: string;
}

export interface AgentCapabilityManifest {
  agent_id: string;
  display_name: string;
  skills: string[];
  cost_tier: string;
  avg_latency_ms: number;
  online_status: boolean;
  max_context_tokens: number;
  endpoint?: string;
  last_heartbeat_at?: string;
  metadata?: Record<string, any>;
}

export enum ComputerUseTier {
  TIER_0_SAFE = 0,
  TIER_1_SOFT = 1,
  TIER_2_AMBER = 2,
  TIER_3_CRITICAL = 3,
}

export interface ComputerUseAction {
  action_id: string;
  action_type: string;
  target_label: string;
  window_title: string;
  app_bridge?: string;
  payload: Record<string, any>;
  tier: ComputerUseTier;
  hard_blocked: boolean;
  coordinates?: { x: number; y: number };
  thread_id?: string;
  created_at: string;
}

export interface ThreadSnapshotRecord {
  id: string;
  thread_id: string;
  repo_path?: string;
  snapshot: Record<string, any>;
  reverted: boolean;
  created_at: string;
}

export interface BlackboardArtifactRecord {
  uri: string;
  thread_id: string;
  artifact_type: string;
  file_path: string;
  metadata: Record<string, any>;
  created_at: string;
}
