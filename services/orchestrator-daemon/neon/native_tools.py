"""
Native Local Function Tools (Tier 2 of Capability Registry)
Ultra-low-latency typed primitives for Dia DOM extraction, HUD orb mood, element highlighting,
and local clipboard inspection.
"""
import asyncio
import platform
from typing import Any, Awaitable, Callable, Dict, List, Optional

from contracts.schemas import PermissionTier
from .dia_bridge import dia_bridge

BroadcastFn = Callable[[str, Dict[str, Any]], Awaitable[None]]


class NativeToolRegistry:
    def __init__(self):
        self._broadcast: Optional[BroadcastFn] = None
        self.schemas: Dict[str, Dict[str, Any]] = {
            "native__dia_extract_dom": {
                "description": "Extract a pruned, PII-redacted DOM tree and optional screenshot from the active Dia tab.",
                "tier": int(PermissionTier.TIER_0_SAFE),
                "parameters": {"include_screenshot": "bool"},
            },
            "native__dia_click_element": {
                "description": "Click a tagged data-nolan-id interactive element on the active Dia browser tab.",
                "tier": int(PermissionTier.TIER_1_SOFT),  # HITL approval required on Dia submit/click
                "parameters": {"nolan_id": "string"},
            },
            "native__hud_highlight_selector": {
                "description": "Draw amber holographic highlight bounding boxes around data-nolan-id elements in Dia.",
                "tier": int(PermissionTier.TIER_0_SAFE),
                "parameters": {"ids": "list[string]", "note": "string"},
            },
            "native__hud_set_orb_mood": {
                "description": "Set the Nolan 3D orb visual state (IDLE, LISTENING, THINKING, SPEAKING, INSPECTING_PAGE, APPROVAL_REQUIRED).",
                "tier": int(PermissionTier.TIER_0_SAFE),
                "parameters": {"state": "string"},
            },
            "native__clipboard_read": {
                "description": "Read current plain-text clipboard content on Windows workstation.",
                "tier": int(PermissionTier.TIER_0_SAFE),
                "parameters": {},
            },
        }

    def bind_broadcast(self, broadcast: BroadcastFn):
        self._broadcast = broadcast

    def list_tools(self) -> List[Dict[str, Any]]:
        return [{"name": k, **v} for k, v in self.schemas.items()]

    def get_tier(self, tool_name: str) -> PermissionTier:
        meta = self.schemas.get(tool_name)
        if not meta:
            return PermissionTier.TIER_1_SOFT
        return PermissionTier(int(meta["tier"]))

    async def invoke(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name == "native__dia_extract_dom":
            return await dia_bridge.rpc("INSPECT_ACTIVE_TAB", {"includeScreenshot": bool(args.get("include_screenshot", True))})

        if tool_name == "native__dia_click_element":
            return await dia_bridge.rpc("CLICK_ELEMENT", {"nolanId": str(args.get("nolan_id", ""))})

        if tool_name == "native__hud_highlight_selector":
            ids = args.get("ids", [])
            note = str(args.get("note", ""))
            res = await dia_bridge.rpc("HIGHLIGHT_ELEMENTS", {"ids": ids, "note": note})
            if self._broadcast:
                await self._broadcast("hud.highlight.applied", {"ids": ids, "note": note})
            return {"ok": True, "highlighted": ids, "dia": res}

        if tool_name == "native__hud_set_orb_mood":
            mood = str(args.get("state", "IDLE")).upper()
            if self._broadcast:
                await self._broadcast("hud.orb.mood", {"state": mood})
            return {"ok": True, "state": mood}

        if tool_name == "native__clipboard_read":
            if platform.system() != "Windows":
                return {"ok": True, "text": ""}
            try:
                proc = await asyncio.create_subprocess_exec(
                    "powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-Clipboard",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                out, _ = await asyncio.wait_for(proc.communicate(), timeout=3.0)
                return {"ok": True, "text": out.decode("utf-8", errors="replace").strip()[:2000]}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}

        return {"ok": False, "error": f"Unknown native tool '{tool_name}'."}


native_tools = NativeToolRegistry()
