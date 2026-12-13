"""
Project J.A.R.V.I.S. Core Contracts & Schemas
"""
from enum import Enum, IntEnum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field, field_validator, model_validator
import hashlib
import uuid
from datetime import datetime, timezone


class PermissionTier(IntEnum):
    TIER_0_SAFE = 0
    TIER_1_SOFT = 1
    TIER_2_AMBER = 2
    TIER_3_CRITICAL = 3


class PermissionResolution(str, Enum):
    AUTO = "AUTO"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    DENIED = "DENIED"
    REVERTED = "REVERTED"


class ModelTarget(str, Enum):
    HYDROGEN = "HYDROGEN"
    HOMELAB_QWEN = "HOMELAB_QWEN"
    ARGON = "ARGON"
    CLAUDE = "CLAUDE"
    AGY_FLASH = "AGY_FLASH"
    GEMINI_PRO = "GEMINI_PRO"
    CHATGPT = "CHATGPT"


class InputMode(str, Enum):
    VOICE = "VOICE"
    TEXT = "TEXT"
    FILE = "FILE"
    SIRI = "SIRI"


class NodeStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSED_AT_GATE = "PAUSED_AT_GATE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ProtocolId(str, Enum):
    MORNING_BOOT = "PROTOCOL_01_MORNING_BOOT"
    DEEP_SPRINT = "PROTOCOL_02_DEEP_SPRINT"
    ACADEMIC_ATTACK = "PROTOCOL_03_ACADEMIC_ATTACK"
    PRE_CLASS_ALERT = "PROTOCOL_04_PRE_CLASS_ALERT"
    DAVINCI_BUILD_WATCH = "PROTOCOL_05_DAVINCI_BUILD_WATCH"
    SIRI_DESK_PREWARM = "PROTOCOL_06_SIRI_DESK_PREWARM"
    CONTEXT_SWITCH = "PROTOCOL_07_CONTEXT_SWITCH"
    NIGHT_SHUTDOWN = "PROTOCOL_08_NIGHT_SHUTDOWN"


class IotDomain(str, Enum):
    LIGHT = "LIGHT"
    SWITCH = "SWITCH"
    CLIMATE = "CLIMATE"
    MEDIA = "MEDIA"
    IOS_DEVICE = "IOS_DEVICE"


class VoiceEngineType(str, Enum):
    WISPR_FLOW = "WISPR_FLOW"
    FASTER_WHISPER = "FASTER_WHISPER"
    SYSTEM_DEFAULT = "SYSTEM_DEFAULT"


class WisprFlowFormatMode(str, Enum):
    AUTO = "auto"
    CODE_COMMAND = "code_command"
    FORMAL_DOC = "formal_doc"
    ACADEMIC_ESSAY = "academic_essay"
    BULLET_LIST = "bullet_list"


class WisprFlowContext(BaseModel):
    active_app: Optional[str] = None
    window_title: Optional[str] = None
    language: str = "en"
    format_mode: WisprFlowFormatMode = WisprFlowFormatMode.AUTO
    vocabulary_boost: List[str] = Field(default_factory=list)


# --- Request & Payload Models ---

class CommandRequest(BaseModel):
    session_id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()))
    input_mode: InputMode = InputMode.TEXT
    prompt: str
    active_repo_path: Optional[str] = None
    file_attachments: List[str] = Field(default_factory=list)
    screen_capture_b64: Optional[str] = None
    override_model: Optional[ModelTarget] = None


class SiriWebhookPayload(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    voice_transcript: str
    ios_focus_mode: Optional[str] = None
    battery_level: Optional[float] = None
    location_zone: Optional[str] = None
    clipboard_content: Optional[str] = None
    signature: str


class PermissionGateRequest(BaseModel):
    gate_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    dag_id: str
    tier: PermissionTier
    mcp_server: str
    tool_name: str
    payload_preview: Dict[str, Any]
    affected_paths: List[str] = Field(default_factory=list)
    diff_patch: Optional[str] = None
    explanation: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PermissionResolveRequest(BaseModel):
    gate_id: str
    resolution: PermissionResolution
    resolved_by: str = "UI_CLICK"  # VOICE | UI_CLICK | PASSKEY
    passkey: Optional[str] = None


class DagTaskNode(BaseModel):
    node_id: str
    title: str
    model_target: ModelTarget
    dependencies: List[str] = Field(default_factory=list)
    status: NodeStatus = NodeStatus.QUEUED
    permission_tier: PermissionTier = PermissionTier.TIER_0_SAFE
    input_payload: Dict[str, Any] = Field(default_factory=dict)
    output_result: Optional[str] = None
    latency_ms: Optional[float] = None
    tokens_in: Optional[int] = 0
    tokens_out: Optional[int] = 0


class DagExecutionGraph(BaseModel):
    dag_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    prompt: str
    nodes: List[DagTaskNode] = Field(default_factory=list)
    active_node_id: Optional[str] = None
    status: NodeStatus = NodeStatus.QUEUED
    execution_time_ms: Optional[float] = 0.0


class LightingState(BaseModel):
    entity_id: str
    name: str
    is_on: bool
    brightness_pct: int = Field(ge=0, le=100, default=80)
    kelvin: int = Field(ge=2000, le=6500, default=4500)
    rgb_hex: Optional[str] = "#38bdf8"


class IotEntityState(BaseModel):
    entity_id: str
    domain: IotDomain
    friendly_name: str
    state_json: Dict[str, Any]
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WebSocketEvent(BaseModel):
    event_type: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: Dict[str, Any]


# --- Autonomous Engine, Hooks, Notifications & Voice Call Contracts ---

class PresenceState(str, Enum):
    AT_DESK = "AT_DESK"
    IDLE = "IDLE"
    AWAY = "AWAY"
    DND_SLEEP = "DND_SLEEP"


class HookTriggerType(str, Enum):
    CRON = "CRON"
    INTERVAL = "INTERVAL"
    EVENT = "EVENT"
    WEBHOOK = "WEBHOOK"
    PRESENCE = "PRESENCE"


class HookActionType(str, Enum):
    DAG_COMMAND = "DAG_COMMAND"
    PROTOCOL = "PROTOCOL"
    MCP_TOOL = "MCP_TOOL"
    NOTIFY = "NOTIFY"
    CALL_USER = "CALL_USER"
    SKILL_RUN = "SKILL_RUN"


class NotificationSeverity(str, Enum):
    INFO = "INFO"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class NotificationChannel(str, Enum):
    HUD = "HUD"
    WINDOWS_TOAST = "WINDOWS_TOAST"
    IOS_PUSH = "IOS_PUSH"
    TELEGRAM = "TELEGRAM"
    DISCORD = "DISCORD"
    SMS = "SMS"
    PHONE_CALL = "PHONE_CALL"


class JarvisEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    topic: str
    source: str = "SYSTEM"
    severity: NotificationSeverity = NotificationSeverity.INFO
    payload: Dict[str, Any] = Field(default_factory=dict)
    fingerprint: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class HookRule(BaseModel):
    id: str = Field(default_factory=lambda: f"hook-{uuid.uuid4().hex[:8]}")
    name: str
    description: str = ""
    enabled: bool = True
    trigger_type: HookTriggerType
    trigger_config: Dict[str, Any] = Field(default_factory=dict)
    condition: Dict[str, Any] = Field(default_factory=dict)
    action_type: HookActionType
    action_config: Dict[str, Any] = Field(default_factory=dict)
    severity: NotificationSeverity = NotificationSeverity.NORMAL
    cooldown_sec: int = Field(default=300, ge=0)
    only_when_away: bool = False
    quiet_hours_bypass: bool = False
    max_tier: PermissionTier = PermissionTier.TIER_1_SOFT
    last_triggered_at: Optional[datetime] = None


class HookRunRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    hook_id: str
    event_topic: str
    event_payload: Dict[str, Any] = Field(default_factory=dict)
    status: str = "COMPLETED"  # COMPLETED | SKIPPED_COOLDOWN | SKIPPED_PRESENCE | PAUSED_AT_GATE | FAILED | BUDGET_DEGRADED
    dag_id: Optional[str] = None
    output_summary: Optional[str] = None
    error_text: Optional[str] = None
    latency_ms: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NotificationRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    severity: NotificationSeverity = NotificationSeverity.NORMAL
    title: str
    body: str
    source_hook_id: Optional[str] = None
    gate_id: Optional[str] = None
    channels_dispatched: List[str] = Field(default_factory=list)
    ack_status: str = "PENDING"  # PENDING | ACKED | ESCALATED | EXPIRED
    ack_by: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    acked_at: Optional[datetime] = None


class VoiceCallRecord(BaseModel):
    id: str = Field(default_factory=lambda: f"call-{uuid.uuid4().hex[:10]}")
    twilio_call_sid: Optional[str] = None
    direction: str = "OUTBOUND"  # OUTBOUND | INBOUND
    to_number: str = ""
    reason: str = ""
    status: str = "INITIATED"  # INITIATED | RINGING | IN_PROGRESS | COMPLETED | FAILED | SIMULATED
    transcript: List[Dict[str, Any]] = Field(default_factory=list)
    tools_invoked: List[Dict[str, Any]] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ended_at: Optional[datetime] = None
    duration_sec: float = 0.0


class TokenBudgetStatus(BaseModel):
    hourly_tokens_used: int = 0
    hourly_token_limit: int = 50000
    daily_tokens_used: int = 0
    daily_token_limit: int = 300000
    cache_hits_today: int = 0
    tokens_saved_estimate: int = 0
    hourly_calls_placed: int = 0
    hourly_call_limit: int = 3
    degraded_mode: bool = False


class WatcherStatus(BaseModel):
    name: str
    status: str = "IDLE"  # RUNNING | IDLE | DEGRADED | ERROR | DISABLED
    last_poll_at: Optional[str] = None
    error_count: int = 0
    last_error: Optional[str] = None
    events_emitted: int = 0


# --- A2A Bus, Blackboard Vault, Capability Registry, Computer Use & Time-Travel Contracts ---

class A2APerformative(str, Enum):
    DELEGATE = "DELEGATE"
    CRITIQUE = "CRITIQUE"
    REQUEST_CONTEXT = "REQUEST_CONTEXT"
    ARTIFACT_HANDOFF = "ARTIFACT_HANDOFF"
    ESCALATE = "ESCALATE"


class A2AGuardrails(BaseModel):
    hop_count: int = Field(default=1, ge=1)
    max_hops: int = Field(default=4, ge=1, le=4)
    remaining_token_budget: int = Field(default=12000, ge=0)


class A2APayload(BaseModel):
    summary: str
    artifact_uris: List[str] = Field(default_factory=list)
    expected_output: str = ""
    intent_hash: str = ""

    @field_validator("intent_hash", mode="before")
    @classmethod
    def _coerce_none_intent_hash(cls, v: Any) -> str:
        return "" if v is None else str(v)

    @model_validator(mode="after")
    def _compute_intent_hash(self) -> "A2APayload":
        if not self.intent_hash:
            raw = f"{self.summary}|{self.expected_output}".encode("utf-8")
            self.intent_hash = hashlib.sha256(raw).hexdigest()[:16]
        return self


class A2AMessageEnvelope(BaseModel):
    msg_id: str = Field(default_factory=lambda: f"a2a_{uuid.uuid4().hex[:8]}")
    thread_id: str
    from_agent: str
    to_agent: str
    performative: A2APerformative
    payload: A2APayload
    guardrails: A2AGuardrails = Field(default_factory=A2AGuardrails)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentCapabilityManifest(BaseModel):
    agent_id: str
    display_name: str = ""
    skills: List[str] = Field(default_factory=list)
    cost_tier: str = "LOCAL_FREE"  # LOCAL_FREE | LOW | MEDIUM | HIGH
    avg_latency_ms: float = 0.0
    online_status: bool = True
    max_context_tokens: int = 32768
    endpoint: Optional[str] = None
    last_heartbeat_at: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ComputerUseTier(IntEnum):
    TIER_0_SAFE = 0
    TIER_1_SOFT = 1
    TIER_2_AMBER = 2
    TIER_3_CRITICAL = 3


class ComputerUseAction(BaseModel):
    action_id: str = Field(default_factory=lambda: f"cu_{uuid.uuid4().hex[:8]}")
    action_type: str
    target_label: str = ""
    window_title: str = ""
    app_bridge: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    tier: ComputerUseTier = ComputerUseTier.TIER_0_SAFE
    hard_blocked: bool = False
    coordinates: Optional[Dict[str, int]] = None
    thread_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ThreadSnapshotRecord(BaseModel):
    id: str = Field(default_factory=lambda: f"snap_{uuid.uuid4().hex[:10]}")
    thread_id: str
    repo_path: Optional[str] = None
    snapshot: Dict[str, Any] = Field(default_factory=dict)
    reverted: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
