"""
Connector Contracts & Standardized Interfaces for Project J.A.R.V.I.S.
Standardizes every target behind one ConnectorAdapter interface (send, stream, resume, health).
"""
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Optional
from pydantic import BaseModel, Field


class TargetConnector(str, Enum):
    AGY_CLI = "agy_cli"
    ANTIGRAVITY_APP = "antigravity_app"
    CLAUDE_CODE = "claude_code"
    CLAUDE_DESKTOP = "claude_desktop"
    GEMINI_CHAT = "gemini_chat"


class HealthStatus(str, Enum):
    ONLINE = "ONLINE"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"
    UNCONFIGURED = "UNCONFIGURED"


class StreamEventType(str, Enum):
    TEXT_DELTA = "text_delta"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    PERMISSION_REQUEST = "permission_request"
    USAGE = "usage"
    STATUS_CHANGE = "status_change"
    ERROR = "error"
    DONE = "done"


class ConnectorHealth(BaseModel):
    target: TargetConnector
    status: HealthStatus
    version: Optional[str] = None
    auth_valid: bool = False
    auth_type: str = "UNKNOWN"
    latency_ms: Optional[float] = None
    error_message: Optional[str] = None
    pill_color: str = "#ef4444"  # Green: #22c55e, Amber: #f59e0b, Red: #ef4444
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StreamEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: StreamEventType
    session_id: str
    target: TargetConnector
    text_delta: Optional[str] = None
    tool_name: Optional[str] = None
    tool_call_id: Optional[str] = None
    arguments: Optional[Dict[str, Any]] = None
    permission_id: Optional[str] = None
    permission_payload: Optional[Dict[str, Any]] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ConnectorResponse(BaseModel):
    session_id: str
    target: TargetConnector
    text: str
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    success: bool = True
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConnectorAdapter(ABC):
    """
    Standardized abstract base class for all target orchestrator connectors.
    Provides uniform execution, event streaming, session resumption, and health diagnostics.
    """

    @property
    @abstractmethod
    def target(self) -> TargetConnector:
        """The identifier of the target connector."""
        pass

    @abstractmethod
    async def send(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> ConnectorResponse:
        """Single-shot or non-streaming execution against the target."""
        pass

    @abstractmethod
    async def stream(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Live token and tool streaming generator for interactive HUDs."""
        pass

    @abstractmethod
    async def resume(
        self,
        session_id: str,
        prompt: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Resumes an existing multi-turn conversation session."""
        pass

    @abstractmethod
    async def health(self) -> ConnectorHealth:
        """Non-blocking health and version watchdog probe."""
        pass
