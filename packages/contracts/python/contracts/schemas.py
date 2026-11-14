"""
Project J.A.R.V.I.S. Core Contracts & Schemas
"""
from enum import Enum, IntEnum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field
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
