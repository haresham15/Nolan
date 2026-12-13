"""
Home Lab Watchdog & Circuit Breaker (N.O.L.A.N. v3.0 Phase 2)
- Polls Home Lab inference node (`llama-server` / `vllm`) and AetherGate gateway every 15s
- Evaluates the 500ms health ping + 85% RAM/VRAM pressure + >4 concurrent job queue depth
- Trips an automatic Smart Circuit Breaker for cloud fallback + HUD toast notification
- Supports live routing policy toggles (`LOCAL_FIRST`, `HYBRID_BALANCED`, `CLOUD_ONLY`)
"""
import asyncio
from datetime import datetime, timezone
from enum import Enum
import os
import time
from typing import Any, Awaitable, Callable, Dict, Optional

import httpx
from pydantic import BaseModel, Field

from security.keyring_bridge import keyring_bridge


class RoutingPolicy(str, Enum):
    LOCAL_FIRST = "LOCAL_FIRST"
    HYBRID_BALANCED = "HYBRID_BALANCED"
    CLOUD_ONLY = "CLOUD_ONLY"


class HomeLabStatusSnapshot(BaseModel):
    online: bool = False
    endpoint: str
    aethergate_endpoint: str
    active_model: str = "qwen-35b-local"
    latency_ms: Optional[float] = None
    cpu_temp_c: Optional[float] = None
    gpu_temp_c: Optional[float] = None
    ram_used_pct: float = 0.0
    vram_used_pct: float = 0.0
    queue_depth: int = 0
    aethergate_online: bool = False
    aethergate_cache_hit_rate: float = 0.0
    circuit_open: bool = True
    circuit_reason: Optional[str] = "NOT_PROBED"
    routing_policy: RoutingPolicy = RoutingPolicy.LOCAL_FIRST
    last_checked_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]


class HomeLabWatchdog:
    """Monitors the Tailscale-connected Home Lab Qwen node and AetherGate cache."""

    PING_TIMEOUT_SEC = 0.5
    PRESSURE_THRESHOLD_PCT = 85.0
    MAX_QUEUE_DEPTH = 4

    def __init__(self, poll_interval_sec: float = 15.0):
        self.poll_interval_sec = poll_interval_sec
        self._policy = RoutingPolicy.LOCAL_FIRST
        self._broadcast: Optional[BroadcastFn] = None
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._active_jobs = 0
        self._snapshot = HomeLabStatusSnapshot(
            endpoint=self.get_inference_base_url(),
            aethergate_endpoint=self.get_aethergate_base_url(),
        )

    @staticmethod
    def get_inference_base_url() -> str:
        raw = (
            keyring_bridge.get_secret("HOMELAB_API_URL")
            or os.getenv("NOLAN_HOMELAB_URL")
            or "http://127.0.0.1:8080"
        )
        return raw.rstrip("/")

    @staticmethod
    def get_aethergate_base_url() -> str:
        raw = (
            keyring_bridge.get_secret("HOMELAB_AETHERGATE_URL")
            or os.getenv("NOLAN_AETHERGATE_URL")
            or "http://127.0.0.1:8081"
        )
        return raw.rstrip("/")

    def bind_broadcast(self, broadcast: BroadcastFn) -> None:
        self._broadcast = broadcast

    def get_routing_policy(self) -> RoutingPolicy:
        return self._policy

    def set_routing_policy(self, policy: RoutingPolicy) -> HomeLabStatusSnapshot:
        self._policy = policy
        self._snapshot.routing_policy = policy
        return self._snapshot

    def increment_queue(self, delta: int) -> None:
        self._active_jobs = max(0, self._active_jobs + delta)
        self._snapshot.queue_depth = self._active_jobs

    def get_snapshot(self) -> HomeLabStatusSnapshot:
        return self._snapshot

    def evaluate_circuit_breaker(
        self,
        online: bool,
        ram_used_pct: float,
        vram_used_pct: float,
        queue_depth: int,
    ) -> tuple[bool, Optional[str]]:
        if not online:
            return True, "HEALTH_PING_FAILED"
        if ram_used_pct > self.PRESSURE_THRESHOLD_PCT or vram_used_pct > self.PRESSURE_THRESHOLD_PCT:
            return True, "MEMORY_PRESSURE_EXCEEDED_85PCT"
        if queue_depth > self.MAX_QUEUE_DEPTH:
            return True, "QUEUE_DEPTH_EXCEEDED_4"
        return False, None

    def should_route_to_homelab(self, domain: str = "general") -> tuple[bool, Optional[str]]:
        """Determines whether a task should execute on the Home Lab Qwen node or degrade to Cloud."""
        if self._policy == RoutingPolicy.CLOUD_ONLY:
            return False, "POLICY_CLOUD_ONLY"
        if self._policy == RoutingPolicy.HYBRID_BALANCED and domain in {"engineering", "architecture"}:
            return False, "HYBRID_FRONTIER_DOMAIN"
        if self._snapshot.circuit_open:
            return False, self._snapshot.circuit_reason or "CIRCUIT_OPEN"
        return True, None

    async def probe_once(self) -> HomeLabStatusSnapshot:
        """Executes a 500ms-bounded health & telemetry probe against Home Lab and AetherGate."""
        base = self.get_inference_base_url()
        aether_base = self.get_aethergate_base_url()
        prev_circuit = self._snapshot.circuit_open

        online = False
        latency_ms: Optional[float] = None
        active_model = self._snapshot.active_model
        ram_pct = 0.0
        vram_pct = 0.0
        cpu_temp: Optional[float] = None
        gpu_temp: Optional[float] = None
        remote_queue = self._active_jobs
        aether_online = False
        aether_hit_rate = self._snapshot.aethergate_cache_hit_rate

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.PING_TIMEOUT_SEC) as client:
                resp = await client.get(f"{base}/health")
                latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
                if resp.status_code == 200:
                    online = True
                    if resp.headers.get("content-type", "").startswith("application/json"):
                        data = resp.json()
                        active_model = str(data.get("model") or active_model)
                        ram_pct = float(data.get("ram_used_pct") or 0.0)
                        vram_pct = float(data.get("vram_used_pct") or 0.0)
                        cpu_temp = data.get("cpu_temp_c")
                        gpu_temp = data.get("gpu_temp_c")
                        if "queue_depth" in data:
                            remote_queue = max(self._active_jobs, int(data["queue_depth"]))
        except Exception:
            online = False

        try:
            async with httpx.AsyncClient(timeout=self.PING_TIMEOUT_SEC) as client:
                ar = await client.get(f"{aether_base}/health")
                if ar.status_code == 200:
                    aether_online = True
                    if ar.headers.get("content-type", "").startswith("application/json"):
                        adata = ar.json()
                        aether_hit_rate = float(adata.get("cache_hit_rate") or aether_hit_rate)
        except Exception:
            aether_online = False

        circuit_open, reason = self.evaluate_circuit_breaker(online, ram_pct, vram_pct, remote_queue)
        self._snapshot = HomeLabStatusSnapshot(
            online=online,
            endpoint=base,
            aethergate_endpoint=aether_base,
            active_model=active_model,
            latency_ms=latency_ms,
            cpu_temp_c=cpu_temp,
            gpu_temp_c=gpu_temp,
            ram_used_pct=ram_pct,
            vram_used_pct=vram_pct,
            queue_depth=remote_queue,
            aethergate_online=aether_online,
            aethergate_cache_hit_rate=aether_hit_rate,
            circuit_open=circuit_open,
            circuit_reason=reason,
            routing_policy=self._policy,
            last_checked_at=datetime.now(timezone.utc).isoformat(),
        )

        if self._broadcast:
            await self._broadcast("homelab.status.update", self._snapshot.model_dump(mode="json"))
            if not prev_circuit and circuit_open and self._policy != RoutingPolicy.CLOUD_ONLY:
                await self._broadcast(
                    "homelab.circuit.degraded",
                    {
                        "reason": reason,
                        "fallback": "CLOUD",
                        "message": f"Home Lab circuit breaker tripped ({reason}); routing degraded to Cloud.",
                    },
                )
        return self._snapshot

    async def check_aethergate_cache(self, prompt: str, namespace: str = "default") -> Optional[Dict[str, Any]]:
        """Queries AetherGate Redis HNSW semantic cache with a fast 150ms budget."""
        if not self._snapshot.aethergate_online:
            return None
        try:
            async with httpx.AsyncClient(timeout=0.15) as client:
                r = await client.post(
                    f"{self.get_aethergate_base_url()}/v1/cache/lookup",
                    json={"prompt": prompt, "namespace": namespace},
                )
                if r.status_code == 200:
                    data = r.json()
                    if data.get("hit"):
                        return data.get("value")
        except Exception:
            pass
        return None

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _poll_loop(self) -> None:
        while self._running:
            try:
                await self.probe_once()
            except asyncio.CancelledError:
                break
            except Exception:
                pass
            await asyncio.sleep(self.poll_interval_sec)


homelab_watchdog = HomeLabWatchdog()
