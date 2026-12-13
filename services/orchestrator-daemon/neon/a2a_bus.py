"""
A2A Message Bus with SQLite Persistence & Anti-Loop Guardrails (N.O.L.A.N. v3.1)
- Pub/sub delivery by target agent_id
- SQLite persistence (`a2a_messages`) with restart-safe cycle detection
- Hop ceiling enforcement (`hop_count <= max_hops`, ceiling 4) -> `MAX_HOPS_EXCEEDED`
- Cycle tuple enforcement (`thread_id, from_agent, to_agent, payload.intent_hash`) -> `CYCLE_DETECTED`
- Mirrors accepted messages to `event_bus` + HUD WebSocket (`a2a.message`) and rejections (`a2a.escalation`)
"""
import asyncio
from collections import OrderedDict
import inspect
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple
import weakref

from autonomy.event_bus import event_bus
from contracts.schemas import (
    A2AMessageEnvelope,
    A2APerformative,
    NotificationSeverity,
)
from database.db import db

MAX_HOPS_CEILING = 4
MAX_CACHED_THREADS = 512

BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]
A2AHandler = Callable[[A2AMessageEnvelope], Any]
CycleTuple = Tuple[str, str, str]


class A2ABus:
    """SQLite-backed Agent-to-Agent pub/sub bus with anti-loop guardrails."""

    def __init__(self, database: Optional[Any] = db, bus: Optional[Any] = event_bus):
        self._db = database
        self._event_bus = bus
        self._broadcast: Optional[BroadcastFn] = None
        self._subscribers: Dict[str, List[A2AHandler]] = {}
        self._seen_cycles: "OrderedDict[str, Set[CycleTuple]]" = OrderedDict()
        self._memory_log: List[Dict[str, Any]] = []
        self._thread_locks: "weakref.WeakValueDictionary[Tuple[int, str], asyncio.Lock]" = (
            weakref.WeakValueDictionary()
        )

    def bind_broadcast(self, broadcast: BroadcastFn) -> None:
        self._broadcast = broadcast

    def is_broadcast_bound(self, broadcast: Optional[BroadcastFn] = None) -> bool:
        if broadcast is None:
            return self._broadcast is not None
        return self._broadcast == broadcast

    def subscribe(self, agent_id: str, handler: A2AHandler) -> None:
        handlers = self._subscribers.setdefault(agent_id, [])
        if handler not in handlers:
            handlers.append(handler)

    def unsubscribe(self, agent_id: str, handler: A2AHandler) -> None:
        handlers = self._subscribers.get(agent_id)
        if not handlers:
            return
        self._subscribers[agent_id] = [h for h in handlers if h is not handler]

    def _get_thread_lock(self, thread_id: str) -> asyncio.Lock:
        loop_id = id(asyncio.get_running_loop())
        key = (loop_id, thread_id)
        lock = self._thread_locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._thread_locks[key] = lock
        return lock

    @staticmethod
    def _serialize_message(
        envelope: A2AMessageEnvelope,
        accepted: bool,
        rejection_reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        return {
            "msg_id": envelope.msg_id,
            "thread_id": envelope.thread_id,
            "from_agent": envelope.from_agent,
            "to_agent": envelope.to_agent,
            "performative": envelope.performative.value,
            "payload": envelope.payload.model_dump(mode="json"),
            "intent_hash": envelope.payload.intent_hash,
            "guardrails": envelope.guardrails.model_dump(mode="json"),
            "accepted": accepted,
            "rejection_reason": rejection_reason,
            "created_at": envelope.timestamp.isoformat(),
        }

    @staticmethod
    def _serialize_escalation(envelope: A2AMessageEnvelope, reason: str) -> Dict[str, Any]:
        return {
            "msg_id": envelope.msg_id,
            "thread_id": envelope.thread_id,
            "from_agent": envelope.from_agent,
            "to_agent": envelope.to_agent,
            "performative": envelope.performative.value,
            "reason": reason,
            "summary": f"[{reason}] {envelope.payload.summary}",
            "intent_hash": envelope.payload.intent_hash,
            "hop_count": envelope.guardrails.hop_count,
            "max_hops": envelope.guardrails.max_hops,
            "created_at": envelope.timestamp.isoformat(),
        }

    async def _persist(
        self,
        envelope: A2AMessageEnvelope,
        accepted: bool,
        rejection_reason: Optional[str] = None,
    ) -> None:
        if self._db is not None:
            await self._db.run(
                self._db.save_a2a_message,
                envelope,
                accepted=accepted,
                rejection_reason=rejection_reason,
            )
            return
        self._memory_log.append(self._serialize_message(envelope, accepted, rejection_reason))

    async def _emit(
        self,
        event_type: str,
        payload: Dict[str, Any],
        source: str,
        severity: NotificationSeverity = NotificationSeverity.INFO,
    ) -> None:
        if self._broadcast is not None:
            try:
                await self._broadcast(event_type, payload)
            except Exception as exc:
                print(f"[A2ABus] Broadcast error on '{event_type}': {exc}")
        if self._event_bus is not None:
            try:
                await self._event_bus.publish(
                    topic=event_type,
                    payload=payload,
                    source=source,
                    severity=severity,
                )
            except Exception as exc:
                print(f"[A2ABus] EventBus error on '{event_type}': {exc}")

    async def _load_thread_cycles(self, thread_id: str) -> Set[CycleTuple]:
        cached = self._seen_cycles.get(thread_id)
        if cached is not None:
            self._seen_cycles.move_to_end(thread_id)
            return cached

        seen: Set[CycleTuple] = set()
        if self._db is not None:
            rows = await self._db.run(
                self._db.list_a2a_messages,
                thread_id=thread_id,
                limit=5000,
                accepted_only=True,
            )
            for row in rows:
                seen.add((row["from_agent"], row["to_agent"], row["intent_hash"]))
        self._seen_cycles[thread_id] = seen
        while len(self._seen_cycles) > MAX_CACHED_THREADS:
            self._seen_cycles.popitem(last=False)
        return seen

    async def _is_already_accepted(self, envelope: A2AMessageEnvelope) -> bool:
        if self._db is not None:
            accepted_rows = await self._db.run(
                self._db.list_a2a_messages,
                thread_id=envelope.thread_id,
                limit=5000,
                accepted_only=True,
            )
            for row in accepted_rows:
                if row["msg_id"] == envelope.msg_id:
                    if (
                        row["thread_id"],
                        row["from_agent"],
                        row["to_agent"],
                    ) != (envelope.thread_id, envelope.from_agent, envelope.to_agent):
                        raise ValueError(
                            f"Conflicting msg_id '{envelope.msg_id}': existing envelope belongs to "
                            f"({row['thread_id']}, {row['from_agent']} -> {row['to_agent']})"
                        )
                    return True
            return False

        for item in self._memory_log:
            if item["msg_id"] == envelope.msg_id:
                if (
                    item["thread_id"],
                    item["from_agent"],
                    item["to_agent"],
                ) != (envelope.thread_id, envelope.from_agent, envelope.to_agent):
                    raise ValueError(
                        f"Conflicting msg_id '{envelope.msg_id}': existing envelope belongs to "
                        f"({item['thread_id']}, {item['from_agent']} -> {item['to_agent']})"
                    )
                if item["accepted"]:
                    return True
        return False

    async def _reject(self, envelope: A2AMessageEnvelope, reason: str) -> Dict[str, Any]:
        # Never overwrite an already-accepted row's accepted=1 to accepted=0 on rejected retries.
        if not await self._is_already_accepted(envelope):
            await self._persist(envelope, accepted=False, rejection_reason=reason)
        esc_payload = self._serialize_escalation(envelope, reason)
        await self._emit(
            "a2a.escalation",
            esc_payload,
            source=envelope.from_agent,
            severity=NotificationSeverity.HIGH,
        )
        return {
            "accepted": False,
            "reason": reason,
            "msg_id": envelope.msg_id,
            "thread_id": envelope.thread_id,
        }

    @staticmethod
    async def _safe_deliver(handler: A2AHandler, envelope: A2AMessageEnvelope) -> None:
        try:
            result = handler(envelope)
            if inspect.isawaitable(result):
                await result
        except Exception as exc:
            print(f"[A2ABus] Subscriber error for '{envelope.to_agent}': {exc}")

    async def publish(self, envelope: A2AMessageEnvelope) -> Dict[str, Any]:
        effective_max_hops = min(int(envelope.guardrails.max_hops), MAX_HOPS_CEILING)
        if envelope.guardrails.hop_count > effective_max_hops:
            return await self._reject(envelope, "MAX_HOPS_EXCEEDED")

        cycle_key: CycleTuple = (
            envelope.from_agent,
            envelope.to_agent,
            envelope.payload.intent_hash,
        )
        is_cycle = False
        async with self._get_thread_lock(envelope.thread_id):
            seen = await self._load_thread_cycles(envelope.thread_id)
            if cycle_key in seen:
                is_cycle = True
            else:
                await self._persist(envelope, accepted=True, rejection_reason=None)
                seen.add(cycle_key)

        if is_cycle:
            return await self._reject(envelope, "CYCLE_DETECTED")

        targets = list(self._subscribers.get(envelope.to_agent, []))
        for wildcard_handler in self._subscribers.get("*", []):
            if wildcard_handler not in targets:
                targets.append(wildcard_handler)
        if targets:
            await asyncio.gather(*(self._safe_deliver(h, envelope) for h in targets))

        msg_payload = self._serialize_message(envelope, accepted=True)
        await self._emit("a2a.message", msg_payload, source=envelope.from_agent)

        if envelope.performative == A2APerformative.ESCALATE:
            esc_payload = self._serialize_escalation(
                envelope,
                reason=envelope.payload.summary or "AGENT_ESCALATED",
            )
            await self._emit(
                "a2a.escalation",
                esc_payload,
                source=envelope.from_agent,
                severity=NotificationSeverity.HIGH,
            )

        return {
            "accepted": True,
            "msg_id": envelope.msg_id,
            "thread_id": envelope.thread_id,
            "intent_hash": envelope.payload.intent_hash,
            "message": msg_payload,
        }

    async def list_messages(
        self,
        thread_id: Optional[str] = None,
        limit: int = 50,
        accepted_only: bool = False,
    ) -> List[Dict[str, Any]]:
        if self._db is not None:
            return await self._db.run(
                self._db.list_a2a_messages,
                thread_id=thread_id,
                limit=limit,
                accepted_only=accepted_only,
            )

        items = self._memory_log
        if thread_id:
            items = [m for m in items if m["thread_id"] == thread_id]
        if accepted_only:
            items = [m for m in items if m["accepted"]]
        if not thread_id:
            items = list(reversed(items))
        return items[:limit]


a2a_bus = A2ABus()
