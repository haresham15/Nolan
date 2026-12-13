"""
Semantic Clipboard Pipe (N.O.L.A.N. v3.1)
Monitors OS clipboard safely (when enabled), scrubs credentials via SecretScrubber,
classifies snippets semantically, keeps a bounded 10-item ring buffer, broadcasts
`clipboard.captured`, and supports zero-paste Home Lab dispatch via A2A + Blackboard + Gemini Live.
"""
import asyncio
from collections import deque
from datetime import datetime, timezone
import hashlib
import inspect
import logging
import re
import subprocess
import threading
from typing import TYPE_CHECKING, Any, Callable, Deque, Dict, List, Optional
import uuid

if TYPE_CHECKING:
    from neon.a2a_bus import A2ABus
    from neon.capability_registry import AgentCapabilityRegistry
    from security.secret_scrubber import SecretScrubber
    from workspace.blackboard import BlackboardVault

logger = logging.getLogger(__name__)

REDACTION_MARKER = "__NOLAN_SECRET_REDACTED__"

MAX_CLIPBOARD_BUFFER = 10
MAX_CLIPBOARD_CHARS = 64_000
DEFAULT_POLL_INTERVAL_SECONDS = 1.5

_STACK_TRACE_RE = re.compile(
    r"(Traceback \(most recent call last\)|^\s*at\s+\S+\([^\)]*\)|Exception in thread|panic:|^\s*File \".+\", line \d+)",
    re.MULTILINE,
)
_URL_RE = re.compile(r"^\s*https?://\S+\s*$", re.IGNORECASE)
_DAVINCI_ERROR_RE = re.compile(
    r"(davinci|resolve).{0,80}(error|gpu memory|code\s*-?\d+|failed|render)|error\s+code\s*-?\d+",
    re.IGNORECASE | re.DOTALL,
)
_CODE_HINT_RE = re.compile(
    r"(^|\n)\s*(def |class |async def |import |from \S+ import |function |const |let |export |interface |SELECT |CREATE TABLE |fn )",
    re.MULTILINE,
)


def _default_windows_clipboard_reader() -> Optional[str]:
    """Read raw Unicode text from Windows clipboard via PowerShell without flashing a console window."""
    try:
        ps_script = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-Clipboard -Raw"
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=2,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout
        if proc.returncode != 0 and proc.stderr:
            logger.debug("Windows clipboard read returned %s: %s", proc.returncode, proc.stderr.strip())
    except Exception as exc:
        logger.debug("Windows clipboard read failed: %s", exc)
    return None


class SemanticClipboardPipe:
    """Bounded semantic clipboard buffer + classifier + Home Lab zero-paste dispatcher."""

    def __init__(
        self,
        bus: Optional["A2ABus"] = None,
        registry: Optional["AgentCapabilityRegistry"] = None,
        secret_scrubber: Optional["SecretScrubber"] = None,
        live_session: Optional[Any] = None,
        vault: Optional["BlackboardVault"] = None,
        broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
        reader_fn: Optional[Callable[[], Optional[str]]] = None,
        poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
        max_items: int = MAX_CLIPBOARD_BUFFER,
    ):
        self._bus = bus
        self._registry = registry
        self._scrubber = secret_scrubber
        self._live_session = live_session
        self._vault = vault
        self._broadcast_cb = broadcast_fn
        self._reader_fn = reader_fn or _default_windows_clipboard_reader
        self._poll_interval = max(0.25, float(poll_interval_seconds))
        self._buffer: Deque[Dict[str, Any]] = deque(maxlen=max(1, int(max_items)))
        self._lock = threading.RLock()
        self._last_raw_hash: Optional[str] = None
        self._task: Optional[asyncio.Task] = None
        self._stop_event: Optional[asyncio.Event] = None

    def _get_bus(self) -> "A2ABus":
        if self._bus is not None:
            return self._bus
        from neon.a2a_bus import a2a_bus

        return a2a_bus

    def _get_registry(self) -> "AgentCapabilityRegistry":
        if self._registry is not None:
            return self._registry
        from neon.capability_registry import capability_registry

        return capability_registry

    def _get_scrubber(self) -> "SecretScrubber":
        if self._scrubber is not None:
            return self._scrubber
        from security.secret_scrubber import scrubber

        return scrubber

    def _get_vault(self) -> "BlackboardVault":
        if self._vault is not None:
            return self._vault
        from workspace.blackboard import blackboard_vault

        return blackboard_vault

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def bind_broadcast(self, broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Any]]) -> None:
        self._broadcast_cb = broadcast_fn

    @staticmethod
    def classify_text(text: str) -> str:
        """Classify clipboard snippet into `stack_trace | url | davinci_error | code | text`."""
        sample = (text or "").strip()
        if not sample:
            return "text"
        if _URL_RE.match(sample):
            return "url"
        if _DAVINCI_ERROR_RE.search(sample):
            return "davinci_error"
        if _STACK_TRACE_RE.search(sample):
            return "stack_trace"
        if _CODE_HINT_RE.search(sample):
            return "code"
        return "text"

    def _emit_sync_or_schedule(self, event_type: str, payload: Dict[str, Any]) -> None:
        cb = self._broadcast_cb
        if cb is None:
            return
        try:
            maybe_coro = cb(event_type, payload)
            if inspect.isawaitable(maybe_coro):
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(maybe_coro)
                except RuntimeError:
                    if hasattr(maybe_coro, "close"):
                        maybe_coro.close()
        except Exception as exc:
            logger.warning("Clipboard broadcast failed for %s: %s", event_type, exc)

    async def _emit_async(self, event_type: str, payload: Dict[str, Any]) -> None:
        cb = self._broadcast_cb
        if cb is None:
            return
        try:
            maybe_coro = cb(event_type, payload)
            if inspect.isawaitable(maybe_coro):
                await maybe_coro
        except Exception as exc:
            logger.warning("Async clipboard broadcast failed for %s: %s", event_type, exc)

    def _build_entry(self, raw_text: str) -> Dict[str, Any]:
        # Scrub before truncating so secrets spanning the MAX_CLIPBOARD_CHARS boundary are still redacted.
        scrubbed_full, redaction_count = self._get_scrubber().scrub(raw_text)
        scrubbed = scrubbed_full[:MAX_CLIPBOARD_CHARS]
        kind = self.classify_text(scrubbed)
        first_line = next((ln.strip() for ln in scrubbed.splitlines() if ln.strip()), "")
        preview = first_line[:160] + ("..." if len(first_line) > 160 else "")
        return {
            "id": f"clip_{uuid.uuid4().hex[:10]}",
            "kind": kind,
            "scrubbed_text": scrubbed,
            "preview": preview,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "redacted": redaction_count > 0 or REDACTION_MARKER in scrubbed,
            "redactions": redaction_count,
        }

    def _ingest_internal(self, cleaned: str, dedup: bool, _emit: bool) -> Optional[Dict[str, Any]]:
        digest = hashlib.sha256(
            cleaned[:MAX_CLIPBOARD_CHARS].encode("utf-8", errors="replace")
        ).hexdigest()
        with self._lock:
            if dedup and digest == self._last_raw_hash:
                return None
            entry = self._build_entry(cleaned)
            self._last_raw_hash = digest
            self._buffer.append(entry)

        if _emit:
            self._emit_sync_or_schedule("clipboard.captured", dict(entry))
        return dict(entry)

    def ingest(self, text: str, _emit: bool = True) -> Dict[str, Any]:
        """Scrub, classify, store in bounded ring buffer, and broadcast `clipboard.captured`."""
        cleaned = (text or "").strip()
        if not cleaned:
            raise ValueError("Clipboard text must be non-empty.")
        entry = self._ingest_internal(cleaned, dedup=False, _emit=_emit)
        assert entry is not None
        return entry

    def latest(self) -> Optional[Dict[str, Any]]:
        """Return the most recently captured clipboard entry, if any."""
        with self._lock:
            if not self._buffer:
                return None
            return dict(self._buffer[-1])

    def history(self) -> List[Dict[str, Any]]:
        """Return captured clipboard items newest-first."""
        with self._lock:
            return [dict(item) for item in reversed(self._buffer)]

    def poll_once(self, _emit: bool = True) -> Optional[Dict[str, Any]]:
        """Poll clipboard reader once and ingest atomically only if content hash changed."""
        raw = self._reader_fn()
        if not isinstance(raw, str) or not raw.strip():
            return None
        return self._ingest_internal(raw.strip(), dedup=True, _emit=_emit)

    async def _poll_loop(self) -> None:
        assert self._stop_event is not None
        while not self._stop_event.is_set():
            try:
                entry = await asyncio.to_thread(self.poll_once, False)
                if entry is not None:
                    await self._emit_async("clipboard.captured", dict(entry))
            except Exception as exc:
                logger.warning("Clipboard poll iteration failed: %s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self._poll_interval)
            except asyncio.TimeoutError:
                continue

    async def start(self) -> None:
        if self.is_running:
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        self._stop_event = None

    def _get_live_session(self) -> Any:
        if self._live_session is not None:
            return self._live_session
        from comms.gemini_live_session import gemini_live_session

        return gemini_live_session

    def _resolve_target_agent(self, target_capability: str) -> str:
        skill = (target_capability or "local_inference").strip() or "local_inference"
        candidates = self._get_registry().discover(required_skill=skill)
        if candidates:
            for cand in candidates:
                if cand.online_status:
                    return cand.agent_id
            for cand in candidates:
                if cand.agent_id == "homelab-qwen-35b":
                    return cand.agent_id
            return candidates[0].agent_id
        return "homelab-qwen-35b"

    async def dispatch_latest(
        self,
        target_capability: str = "local_inference",
        instruction: str = "",
        text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Dispatch latest (or provided) clipboard entry to Home Lab / matching capability
        via Shared Blackboard URI (`workspace://artifacts/<thread_id>/clipboard_payload.json`),
        `a2a_bus`, and `gemini_live_session.dispatch_job` without raw-secret leakage.
        """
        if text is not None:
            entry = self.ingest(text, _emit=False)
            await self._emit_async("clipboard.captured", dict(entry))
        else:
            entry = self.latest()
            if entry is None:
                return {"success": False, "error": "Clipboard buffer is empty; copy or provide content first."}

        scrubbed_instruction = ""
        if instruction and instruction.strip():
            scrubbed_instruction, _ = self._get_scrubber().scrub(instruction.strip())

        target_agent = self._resolve_target_agent(target_capability)
        thread_id = f"clip_{uuid.uuid4().hex[:10]}"
        kind = entry["kind"]
        goal_prefix = scrubbed_instruction or f"Analyze copied {kind.replace('_', ' ')} from Semantic Clipboard Pipe"
        summary = f"[{kind}] {goal_prefix}: {entry['preview']}"

        artifact_meta = await asyncio.to_thread(
            self._get_vault().write_artifact,
            thread_id,
            "clipboard_payload.json",
            "clipboard_payload",
            {
                "clipboard_id": entry["id"],
                "kind": kind,
                "scrubbed_text": entry["scrubbed_text"],
                "instruction": scrubbed_instruction,
                "redacted": entry["redacted"],
                "target_capability": target_capability,
                "captured_at": entry["captured_at"],
            },
            {"kind": kind, "redacted": entry["redacted"]},
        )
        artifact_uri = str(artifact_meta["uri"])

        from contracts.schemas import A2AGuardrails, A2AMessageEnvelope, A2APayload, A2APerformative

        envelope = A2AMessageEnvelope(
            thread_id=thread_id,
            from_agent="gemini-live",
            to_agent=target_agent,
            performative=A2APerformative.DELEGATE,
            payload=A2APayload(
                summary=summary[:500],
                artifact_uris=[artifact_uri],
                expected_output="diagnosis_and_next_action",
            ),
            guardrails=A2AGuardrails(hop_count=1, max_hops=4, remaining_token_budget=16000),
        )
        bus_res = await self._get_bus().publish(envelope)
        if not bus_res.get("accepted"):
            return {
                "success": False,
                "error": f"A2A dispatch rejected: {bus_res.get('reason', 'UNKNOWN')}",
                "kind": kind,
                "target_agent": target_agent,
                "thread_id": thread_id,
                "artifact_uri": artifact_uri,
            }

        job_payload: Optional[Dict[str, Any]] = None
        job_id: Optional[str] = None
        job_error: Optional[str] = None
        live = self._get_live_session()
        dispatch_fn = getattr(live, "dispatch_job", None) if live is not None else None
        if callable(dispatch_fn) and getattr(live, "has_dispatch_handler", True):
            try:
                job = await dispatch_fn(
                    goal=goal_prefix,
                    domain="clipboard_pipe",
                    priority="normal",
                    context=entry["scrubbed_text"],
                )
                job_id = job.job_id
                job_payload = job.model_dump(mode="json")
            except Exception as exc:
                logger.warning("Gemini Live dispatch_job failed after A2A publish for %s: %s", thread_id, exc)
                job_error = str(exc)

        out: Dict[str, Any] = {
            "success": True,
            "kind": kind,
            "target_agent": target_agent,
            "thread_id": thread_id,
            "msg_id": envelope.msg_id,
            "artifact_uri": artifact_uri,
            "job_id": job_id,
            "job": job_payload,
            "entry": entry,
        }
        if job_error:
            out["job_error"] = job_error
        return out


clipboard_pipe = SemanticClipboardPipe()
