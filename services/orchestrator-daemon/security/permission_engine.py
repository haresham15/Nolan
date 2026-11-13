"""
Four-Tier Permission & Guardrail Engine
Governs all state-mutating actions, external communications, and physical IoT commands.
"""
from typing import Dict, Any, List, Optional
import uuid
from datetime import datetime, timezone
from contracts.schemas import (
    PermissionTier,
    PermissionResolution,
    PermissionGateRequest,
    PermissionResolveRequest,
)


class PermissionEngine:
    def __init__(self):
        # In-memory storage for active gates awaiting user decision
        self.pending_gates: Dict[str, PermissionGateRequest] = {}
        # History of recent soft actions for 1-click Undo (Tier 1)
        self.undo_stack: List[Dict[str, Any]] = []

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
        return gate

    def resolve_gate(self, resolve_req: PermissionResolveRequest, master_passkey: str = "JARVIS_SECURE_2026") -> Dict[str, Any]:
        gate = self.pending_gates.get(resolve_req.gate_id)
        if not gate:
            return {"success": False, "error": f"Gate {resolve_req.gate_id} not found."}

        # Check Tier 3 authorization passkey
        if gate.tier == PermissionTier.TIER_3_CRITICAL and resolve_req.resolution == PermissionResolution.APPROVED:
            if resolve_req.passkey != master_passkey:
                return {"success": False, "error": "Invalid passkey for Tier-3 critical action."}

        # Remove gate from pending
        del self.pending_gates[resolve_req.gate_id]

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
