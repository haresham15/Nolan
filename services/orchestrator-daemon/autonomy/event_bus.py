"""
J.A.R.V.I.S. Async Typed Event Bus
Supports dot-delimited wildcard topic subscriptions, TTL fingerprint deduplication,
bounded ring-buffer replay, and live WebSocket mirroring to the HUD.
"""
import asyncio
import fnmatch
import time
from collections import deque
from typing import Any, Awaitable, Callable, Deque, Dict, List, Optional, Tuple

from contracts.schemas import JarvisEvent, NotificationSeverity

EventHandler = Callable[[JarvisEvent], Awaitable[None]]


class EventBus:
    def __init__(self, replay_size: int = 250, dedupe_ttl_sec: float = 60.0):
        self._subscribers: List[Tuple[str, EventHandler]] = []
        self._replay: Deque[Dict[str, Any]] = deque(maxlen=replay_size)
        self._dedupe_seen: Dict[str, float] = {}
        self._dedupe_ttl_sec = dedupe_ttl_sec
        self._ws_mirror: Optional[Callable[[str, Dict[str, Any]], Awaitable[None]]] = None

    def set_ws_mirror(self, mirror_fn: Callable[[str, Dict[str, Any]], Awaitable[None]]):
        self._ws_mirror = mirror_fn

    def subscribe(self, topic_pattern: str, handler: EventHandler):
        self._subscribers.append((topic_pattern, handler))

    def unsubscribe(self, handler: EventHandler):
        self._subscribers = [(pat, h) for pat, h in self._subscribers if h is not handler]

    def recent_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        items = list(self._replay)
        return items[-limit:]

    async def publish(
        self,
        topic: str,
        payload: Optional[Dict[str, Any]] = None,
        source: str = "SYSTEM",
        severity: NotificationSeverity = NotificationSeverity.INFO,
        fingerprint: Optional[str] = None,
    ) -> Optional[JarvisEvent]:
        now = time.monotonic()
        # Prune expired fingerprints
        if len(self._dedupe_seen) > 512:
            self._dedupe_seen = {k: v for k, v in self._dedupe_seen.items() if v > now}

        if fingerprint:
            exp = self._dedupe_seen.get(fingerprint)
            if exp and exp > now:
                return None
            self._dedupe_seen[fingerprint] = now + self._dedupe_ttl_sec

        event = JarvisEvent(
            topic=topic,
            source=source,
            severity=severity,
            payload=payload or {},
            fingerprint=fingerprint,
        )
        event_dict = event.model_dump(mode="json")
        self._replay.append(event_dict)

        matched = [h for pat, h in list(self._subscribers) if fnmatch.fnmatch(topic, pat)]
        if matched:
            await asyncio.gather(*(self._safe_invoke(h, event) for h in matched))

        if self._ws_mirror:
            try:
                await self._ws_mirror(f"event.{topic}", event_dict)
            except Exception:
                pass
        return event

    @staticmethod
    async def _safe_invoke(handler: EventHandler, event: JarvisEvent):
        try:
            await handler(event)
        except Exception as exc:
            print(f"[EventBus] Subscriber error on '{event.topic}': {exc}")


event_bus = EventBus()
