"""
Four-Tier Permission & Guardrail Engine
Governs all state-mutating actions, external communications, and physical IoT commands.
"""
from datetime import datetime, timezone
import hmac
import secrets
import time
from typing import Any, Dict, List, Optional
import uuid
from contracts.schemas import (
    PermissionTier,
    PermissionResolution,
    PermissionGateRequest,
    PermissionResolveRequest,
)

VOICE_APPROVAL_CHANNELS = {"VOICE", "VOICE_CALL", "VOICE_LIVE"}


class PermissionEngine:
    def __init__(self):
        # In-memory storage for active gates awaiting user decision
        self.pending_gates: Dict[str, PermissionGateRequest] = {}
        self._away_gates: set[str] = set()
        # History of recent soft actions for 1-click Undo (Tier 1)
        self.undo_stack: List[Dict[str, Any]] = []
        # Rotating 4-digit voice PIN for Tier-2 gates triggered while AWAY
        self._away_pin: Optional[str] = None
        self._away_pin_expires_at: float = 0.0

    def rotate_away_pin(self, ttl_sec: int = 120) -> Dict[str, Any]:
        pin = f"{secrets.randbelow(10000):04d}"
        self._away_pin = pin
        self._away_pin_expires_at = time.time() + max(30, int(ttl_sec))
        return {
            "pin": pin,
            "ttl_sec": max(30, int(ttl_sec)),
            "expires_at": datetime.fromtimestamp(self._away_pin_expires_at, tz=timezone.utc).isoformat(),
        }

    def get_away_pin_status(self) -> Dict[str, Any]:
        now = time.time()
        if not self._away_pin or now >= self._away_pin_expires_at:
            return self.rotate_away_pin()
        return {
            "pin": self._away_pin,
            "ttl_sec": int(self._away_pin_expires_at - now),
            "expires_at": datetime.fromtimestamp(self._away_pin_expires_at, tz=timezone.utc).isoformat(),
        }

    def verify_away_pin(self, candidate: Optional[str]) -> bool:
        if not candidate or not self._away_pin:
            return False
        if time.time() >= self._away_pin_expires_at:
            return False
        return hmac.compare_digest(candidate.strip(), self._away_pin)

    def classify_action(self, mcp_server: str, tool_name: str, payload: Dict[str, Any]) -> PermissionTier:
        """
        Determines the safety tier according to the Master PRD Section 7.
        """
        # Tier 3 (Critical / Destructive)
        if any(w in tool_name.lower() for w in ["delete", "drop", "destroy", "format", "unlock_door", "transfer_funds"]):
            return PermissionTier.TIER_3_CRITICAL
        if "rm -rf" in str(payload) or "DROP TABLE" in str(payload):
            return PermissionTier.TIER_3_CRITICAL

        # Tier 2 (Amber Gate / External Mutation)
        if any(w in tool_name.lower() for w in [
            "send_email", "git_push", "modify_calendar", "npm_install", "pip_install", "execute_terminal", "overwrite_file"
        ]):
            return PermissionTier.TIER_2_AMBER

        # Tier 1 (Soft execute with Undo)
        if any(w in tool_name.lower() for w in [
            "create_draft", "stage_file", "write_branch", "add_task", "antigravity_edit"
        ]):
            return PermissionTier.TIER_1_SOFT

        # Tier 0 (Safe / Read-only / Local IoT)
        return PermissionTier.TIER_0_SAFE

    def create_gate(
        self,
        dag_id: str,
        tier: PermissionTier,
        mcp_server: str,
        tool_name: str,
        payload: Dict[str, Any],
        affected_paths: Optional[List[str]] = None,
        diff_patch: Optional[str] = None,
        explanation: Optional[str] = None,
        triggered_while_away: bool = False,
    ) -> PermissionGateRequest:
        gate_id = str(uuid.uuid4())
        gate = PermissionGateRequest(
            gate_id=gate_id,
            dag_id=dag_id,
            tier=tier,
            mcp_server=mcp_server,
            tool_name=tool_name,
            payload_preview=payload,
            affected_paths=affected_paths or [],
            diff_patch=diff_patch,
            explanation=explanation or f"Execution of {tool_name} requires confirmation.",
            created_at=datetime.now(timezone.utc),
        )
        self.pending_gates[gate_id] = gate
        if triggered_while_away:
            self._away_gates.add(gate_id)
        return gate

    def resolve_gate(
        self,
        resolve_req: PermissionResolveRequest,
        master_passkey: str = "JARVIS_SECURE_2026",
        is_away: bool = False,
    ) -> Dict[str, Any]:
        gate = self.pending_gates.get(resolve_req.gate_id)
        if not gate:
            return {"success": False, "error": f"Gate {resolve_req.gate_id} not found."}

        channel = (resolve_req.resolved_by or "").strip().upper()
        is_voice = channel in VOICE_APPROVAL_CHANNELS or channel.startswith("VOICE")

        # Hard invariant: Tier-3 critical actions are strictly blocked from voice-only approval
        if gate.tier == PermissionTier.TIER_3_CRITICAL and resolve_req.resolution == PermissionResolution.APPROVED:
            if is_voice:
                return {
                    "success": False,
                    "voice_blocked": True,
                    "error": "Tier-3 critical actions are strictly blocked from voice-only approval. Use HUD/2FA.",
                }
            if resolve_req.passkey != master_passkey:
                return {"success": False, "error": "Invalid passkey for Tier-3 critical action."}

        # Tier-2 voice approval while AWAY requires the rotating 4-digit confirmation PIN
        gate_is_away = is_away or (gate.gate_id in self._away_gates)
        if (
            gate.tier == PermissionTier.TIER_2_AMBER
            and resolve_req.resolution == PermissionResolution.APPROVED
            and gate_is_away
            and is_voice
        ):
            if not self.verify_away_pin(resolve_req.passkey):
                return {
                    "success": False,
                    "requires_pin": True,
                    "error": "Tier-2 voice approval while AWAY requires the active rotating 4-digit confirmation PIN.",
                }

        # Remove gate from pending
        del self.pending_gates[resolve_req.gate_id]
        self._away_gates.discard(resolve_req.gate_id)

        return {
            "success": True,
            "gate_id": resolve_req.gate_id,
            "resolution": resolve_req.resolution,
            "resolved_by": resolve_req.resolved_by,
        }

    def register_soft_undo(self, action_id: str, revert_fn_payload: Dict[str, Any]):
        self.undo_stack.append({
            "action_id": action_id,
            "revert_payload": revert_fn_payload,
            "timestamp": datetime.now(timezone.utc),
        })

    def pop_undo(self) -> Optional[Dict[str, Any]]:
        if self.undo_stack:
            return self.undo_stack.pop()
        return None


permission_engine = PermissionEngine()
