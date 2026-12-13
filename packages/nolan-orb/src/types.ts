export type NolanVisualState =
  | "IDLE"
  | "LISTENING"
  | "THINKING"
  | "DISPATCHED_LOCAL"
  | "SPEAKING"
  | "INSPECTING_PAGE"
  | "APPROVAL_REQUIRED";

export interface LiveJobSummary {
  job_id: string;
  goal: string;
  domain: string;
  priority: string;
  status: "QUEUED" | "RUNNING" | "WAITING_APPROVAL" | "COMPLETED" | "FAILED";
  plan_id?: string | null;
  summary?: string;
  pending_gate_id?: string | null;
  error?: string | null;
  latency_ms?: number;
  narrated?: boolean;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
}

export type HydrogenProfile =
  | "hydrogen-browser"
  | "hydrogen-dev"
  | "hydrogen-intel"
  | "hydrogen-ops";

export interface AudioBands {
  /** 80–250 Hz vocal fundamentals [0..1] */
  bass: number;
  /** 300–1800 Hz speech formants [0..1] */
  mid: number;
  /** 1.8–4 kHz sibilance & spark transients [0..1] */
  treble: number;
  /** Overall RMS amplitude [0..1] */
  rms: number;
  /** Decayed transient peak for Bloom intensity spikes [0..1] */
  transientPeak: number;
}

export interface OrbitingWorkerNode {
  workerId: string;
  taskId: string;
  profile: HydrogenProfile;
  label: string;
  status: "SPAWNED" | "TOOL_CALLED" | "WAITING_APPROVAL" | "COMPLETED" | "FAILED";
  lastTool?: string;
  updatedAt: number;
}

export interface PendingOrbApproval {
  gateId: string;
  workerId?: string;
  toolName: string;
  explanation: string;
  tier: number;
}

export interface OrbChatMessage {
  id: string;
  role: "USER" | "NOLAN" | "SYSTEM";
  text: string;
  timestamp: string;
  highlightsCount?: number;
}

export function createEmptyAudioBands(): AudioBands {
  return { bass: 0, mid: 0, treble: 0, rms: 0, transientPeak: 0 };
}
