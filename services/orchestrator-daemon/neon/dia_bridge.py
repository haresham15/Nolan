"""
Dia Browser Extension Bi-Directional WebSocket RPC Hub (/ws/dia)
Allows Neon's `hydrogen-browser` worker to remotely extract pruned DOM snapshots,
capture viewport screenshots, highlight `data-nolan-id` elements, and click elements
on the active Dia Chromium tab with correlated request_id futures.
"""
import asyncio
import json
import uuid
from typing import Any, Dict, Optional

from fastapi import WebSocket, WebSocketDisconnect


class DiaBridgeHub:
    def __init__(self):
        self._active_ws: Optional[WebSocket] = None
        self._pending: Dict[str, asyncio.Future] = {}
        self._last_tab_meta: Dict[str, Any] = {}

    @property
    def connected(self) -> bool:
        return self._active_ws is not None

    def status(self) -> Dict[str, Any]:
        return {
            "connected": self.connected,
            "last_tab": self._last_tab_meta,
            "pending_rpcs": len(self._pending),
        }

    async def handle_websocket(self, websocket: WebSocket):
        await websocket.accept()
        self._active_ws = websocket
        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    msg = json.loads(raw)
                except Exception:
                    continue
                if not isinstance(msg, dict):
                    continue

                if msg.get("type") == "dia.tab_update":
                    self._last_tab_meta = msg.get("payload", {})
                    continue

                req_id = msg.get("request_id")
                if req_id and req_id in self._pending:
                    fut = self._pending.pop(req_id)
                    if not fut.done():
                        fut.set_result(msg.get("result", msg))
        except WebSocketDisconnect:
            pass
        finally:
            if self._active_ws is websocket:
                self._active_ws = None
                for req_id, fut in list(self._pending.items()):
                    if not fut.done():
                        fut.set_exception(RuntimeError("Dia extension disconnected"))
                    self._pending.pop(req_id, None)

    async def rpc(self, action: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10.0) -> Dict[str, Any]:
        if not self._active_ws:
            return {
                "ok": False,
                "connected": False,
                "error": "Dia browser extension is not connected to ws://127.0.0.1:8420/ws/dia.",
            }
        req_id = f"dia-{uuid.uuid4().hex[:10]}"
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending[req_id] = fut
        try:
            await self._active_ws.send_json({
                "request_id": req_id,
                "action": action,
                "params": params or {},
            })
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(req_id, None)
            return {"ok": False, "error": f"Dia RPC '{action}' timed out after {timeout}s."}
        except Exception as exc:
            self._pending.pop(req_id, None)
            return {"ok": False, "error": str(exc)}


dia_bridge = DiaBridgeHub()
