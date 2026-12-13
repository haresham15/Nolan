"""
Four-Tier Permission & Guardrail Engine
Governs all state-mutating actions, external communications, and physical IoT commands.
"""
from datetime import datetime, timezone
import hmac
import json
import re
import secrets
import threading
import time
from typing import Any, Callable, Dict, List, Optional
import uuid
from contracts.schemas import (
    PermissionTier,
    PermissionResolution,
    PermissionGateRequest,
    PermissionResolveRequest,
)

VOICE_APPROVAL_CHANNELS = {"VOICE", "VOICE_CALL", "VOICE_LIVE"}

_COMPUTER_USE_SERVERS = {"computer_use", "computer-use", "desktop_computer_use"}
_COMPUTER_USE_READ_ACTIONS = {"screenshot", "uia_read", "focus_inspect"}
_COMPUTER_USE_SOFT_ACTIONS = {"type_draft", "scroll", "glazewm_switch"}
_COMPUTER_USE_LOCAL_ACTIONS = {
    "type_draft",
    "scroll",
    "glazewm_switch",
    "click",
    "double_click",
    "right_click",
    "type",
    "hotkey",
    "key_press",
    "focus_window",
}
_REGISTRY_MUTATING_ACTIONS = {
    "cli",
    "exec",
    "shell",
    "powershell",
    "cmd",
    "run_command",
    "type",
    "type_draft",
    "write",
    "edit",
    "modify",
    "click",
    "double_click",
    "right_click",
    "submit",
    "send",
    "key",
    "hotkey",
    "paste",
    "reg_write",
    "registry_write",
    "delete",
}

_PASSWORD_MANAGER_RE = re.compile(
    r"(1password|bitwarden|keepass|credential\s+manager|dashlane|lastpass)",
    re.IGNORECASE,
)
_BANKING_DIRECT_RE = re.compile(
    r"(?<![a-z0-9])("
    r"robinhood|fidelity|schwab|e[-*]?trade|chase|bank\s+of\s+america|"
    r"wire[-_\s]+transfer|place[-_\s]+order|execute[-_\s]+trade|transfer[-_\s]+funds"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)
_TRADE_VERB_RE = re.compile(r"(?<![a-z0-9])(buy|sell)(?![a-z0-9])", re.IGNORECASE)
_BROKERAGE_CONTEXT_RE = re.compile(
    r"(?<![a-z0-9])("
    r"brokerage|bank|banking|trading|trade|stock|stocks|equity|equities|options|"
    r"shares|portfolio|checking|savings|wire|ach|ticker|nasdaq|nyse|"
    r"vanguard|ameritrade|webull|ibkr|interactive\s+brokers|coinbase|kraken|"
    r"binance|merrill|citibank|wells\s+fargo|capital\s+one|morgan\s+stanley|goldman"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)
_REGISTRY_TARGET_RE = re.compile(
    r"(?<![a-z0-9])(regedit|registry\s+editor|hklm|hkey_local_machine|hkcu|hkey_current_user)(?![a-z0-9])",
    re.IGNORECASE,
)
_SYSTEM32_TARGET_RE = re.compile(r"(?<![a-z0-9])system32(?![a-z0-9])", re.IGNORECASE)
_DESTRUCTIVE_VERB_RE = re.compile(
    r"(?<![a-z0-9])(delete|remove|remove-item|drop|format|erase|rmdir|del|rm|rd|wipe|shred|unlink|clear-item)(?![a-z0-9])",
    re.IGNORECASE,
)
_REGISTRY_MUTATION_VERB_RE = re.compile(
    r"(?<![a-z0-9])("
    r"add|set|modify|write|edit|update|import|rename|create|"
    r"new-item|new-itemproperty|set-item|set-itemproperty|remove-itemproperty|rename-item|"
    r"reg\s+add|reg\s+delete|reg\s+import|reg\s+copy|reg\s+restore|reg\s+save|reg\s+load|reg\s+unload"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)
_TIER2_ALWAYS_RE = re.compile(r"(?<![a-z0-9])(uac|user\s+account\s+control)(?![a-z0-9])", re.IGNORECASE)
_TIER2_ACTION_RE = re.compile(r"(?<![a-z0-9])(send|submit|publish|purchase|buy)(?![a-z0-9])", re.IGNORECASE)


class PermissionEngine:
    def __init__(self):
        # In-memory storage for active gates awaiting user decision
        self.pending_gates: Dict[str, PermissionGateRequest] = {}
        self._away_gates: set[str] = set()
        self._hard_blocked_gates: set[str] = set()
        # History of recent soft actions for 1-click Undo (Tier 1)
        self.undo_stack: List[Dict[str, Any]] = []
        self._undo_lock = threading.Lock()
        # Rotating 4-digit voice PIN for Tier-2 gates triggered while AWAY
        self._away_pin: Optional[str] = None
        self._away_pin_expires_at: float = 0.0
        # Thread-safe emergency abort signal and registered synchronous hooks
        self._abort_event = threading.Event()
        self._abort_lock = threading.Lock()
        self._abort_hooks: List[Callable[[], Any]] = []

    def register_abort_hook(self, fn: Callable[[], Any]) -> None:
        """Register a synchronous abort callback invoked by trigger_abort()."""
        if not callable(fn):
            return
        with self._abort_lock:
            if fn not in self._abort_hooks:
                self._abort_hooks.append(fn)

    def trigger_abort(self) -> Dict[str, Any]:
        """Immediately set the abort event and invoke all registered abort hooks."""
        self._abort_event.set()
        with self._abort_lock:
            hooks = list(self._abort_hooks)
        triggered = 0
        hook_errors = 0
        for hook in hooks:
            try:
                hook()
                triggered += 1
            except Exception:
                hook_errors += 1
        return {"aborted": True, "hooks_triggered": triggered, "hook_errors": hook_errors}

    def reset_abort(self) -> None:
        """Clear the emergency abort flag."""
        self._abort_event.clear()

    def is_aborted(self) -> bool:
        """Return True when the emergency abort signal is active."""
        return self._abort_event.is_set()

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

    def classify_computer_action(
        self,
        action_type: str,
        target_label: str = "",
        window_title: str = "",
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Classify a Windows Computer Use action across Tiers 0-3.
        Checks Tier-3 hard-block invariants FIRST across action_type, target_label,
        window_title, and serialized payload before evaluating Tier 2/1/0.
        """
        action_norm = (action_type or "").strip().lower()
        payload_str = ""
        if payload is not None:
            try:
                payload_str = json.dumps(payload, sort_keys=True, default=str)
            except Exception:
                payload_str = str(payload)

        haystack = " ".join(
            part for part in (action_type or "", target_label or "", window_title or "", payload_str) if part
        ).lower().replace("\\", "/")

        # Tier 3 Hard Blocks FIRST:
        # 1. Password managers
        if _PASSWORD_MANAGER_RE.search(haystack):
            return {
                "tier": PermissionTier.TIER_3_CRITICAL,
                "hard_blocked": True,
                "reason": "Tier-3 hard block: password manager interaction is strictly prohibited.",
            }

        # 2. Banking / brokerage execution
        if _BANKING_DIRECT_RE.search(haystack) or (
            _TRADE_VERB_RE.search(haystack) and _BROKERAGE_CONTEXT_RE.search(haystack)
        ):
            return {
                "tier": PermissionTier.TIER_3_CRITICAL,
                "hard_blocked": True,
                "reason": "Tier-3 hard block: banking or brokerage execution is strictly prohibited.",
            }

        # 3. Windows Registry / System32 deletion or direct regedit/HKLM/HKCU mutation
        has_reg_target = bool(_REGISTRY_TARGET_RE.search(haystack))
        has_sys32_target = bool(_SYSTEM32_TARGET_RE.search(haystack))
        if (has_reg_target or has_sys32_target) and _DESTRUCTIVE_VERB_RE.search(haystack):
            return {
                "tier": PermissionTier.TIER_3_CRITICAL,
                "hard_blocked": True,
                "reason": "Tier-3 hard block: Windows Registry or System32 deletion is strictly prohibited.",
            }
        if has_reg_target and (
            _REGISTRY_MUTATION_VERB_RE.search(haystack) or action_norm in _REGISTRY_MUTATING_ACTIONS
        ):
            return {
                "tier": PermissionTier.TIER_3_CRITICAL,
                "hard_blocked": True,
                "reason": "Tier-3 hard block: direct Windows Registry mutation is strictly prohibited.",
            }

        # Tier 2: UAC prompts always require Amber Gate
        if _TIER2_ALWAYS_RE.search(haystack) or action_norm in {"send", "submit", "publish", "purchase", "uac"}:
            return {
                "tier": PermissionTier.TIER_2_AMBER,
                "hard_blocked": False,
                "reason": "Tier-2 Amber Gate: external commit, submission, purchase, or UAC action.",
            }

        # Tier 0: Read-only / screenshot / focus inspection
        if action_norm in _COMPUTER_USE_READ_ACTIONS:
            return {
                "tier": PermissionTier.TIER_0_SAFE,
                "hard_blocked": False,
                "reason": "Tier-0 Auto: read-only screen/UIA/focus inspection.",
            }

        # Tier 2: Non-draft actions matching Send/Submit/Publish/Purchase
        if action_norm not in _COMPUTER_USE_SOFT_ACTIONS and _TIER2_ACTION_RE.search(haystack):
            return {
                "tier": PermissionTier.TIER_2_AMBER,
                "hard_blocked": False,
                "reason": "Tier-2 Amber Gate: outbound send, submit, publish, or purchase action.",
            }

        # Tier 1: Local draft typing, scrolling, GlazeWM window switches, and local clicks
        if action_norm in _COMPUTER_USE_LOCAL_ACTIONS:
            return {
                "tier": PermissionTier.TIER_1_SOFT,
                "hard_blocked": False,
                "reason": "Tier-1 Soft Execute: local UI interaction.",
            }

        # Fail closed to Tier-2 Amber Gate for unrecognized non-read action types
        return {
            "tier": PermissionTier.TIER_2_AMBER,
            "hard_blocked": False,
            "reason": f"Tier-2 Amber Gate: unrecognized computer action '{action_norm or 'unknown'}'.",
        }

    def _is_computer_use_payload_hard_blocked(self, tool_name: str, payload: Dict[str, Any]) -> bool:
        classification = self.classify_computer_action(
            action_type=tool_name,
            target_label=str(payload.get("target_label", "")),
            window_title=str(payload.get("window_title", "")),
            payload=payload,
        )
        return bool(classification.get("hard_blocked"))

    def _is_gate_hard_blocked(self, gate: PermissionGateRequest) -> bool:
        if gate.gate_id in self._hard_blocked_gates:
            return True
        if bool(getattr(gate, "hard_blocked", False)):
            return True
        payload = gate.payload_preview if isinstance(gate.payload_preview, dict) else {}
        if payload.get("hard_blocked") is True:
            return True
        if (gate.mcp_server or "").strip().lower() in _COMPUTER_USE_SERVERS:
            if gate.tier == PermissionTier.TIER_3_CRITICAL:
                return True
            if self._is_computer_use_payload_hard_blocked(gate.tool_name, payload):
                return True
        return False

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
        hard_blocked: bool = False,
    ) -> PermissionGateRequest:
        is_computer_use = (mcp_server or "").strip().lower() in _COMPUTER_USE_SERVERS
        payload_dict = payload if isinstance(payload, dict) else {}
        payload_hard_blocked = payload_dict.get("hard_blocked") is True
        computer_use_classified_blocked = (
            is_computer_use and self._is_computer_use_payload_hard_blocked(tool_name, payload_dict)
        )
        if (
            hard_blocked
            or payload_hard_blocked
            or (is_computer_use and tier == PermissionTier.TIER_3_CRITICAL)
            or computer_use_classified_blocked
        ):
            raise ValueError(
                f"Tier-3 computer-use action '{tool_name}' is hard-blocked and cannot be queued for approval."
            )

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

        if resolve_req.resolution == PermissionResolution.APPROVED and self._is_gate_hard_blocked(gate):
            return {
                "success": False,
                "hard_blocked": True,
                "error": "Tier-3 computer-use action is hard-blocked and cannot be approved.",
            }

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
        self._hard_blocked_gates.discard(resolve_req.gate_id)

        return {
            "success": True,
            "gate_id": resolve_req.gate_id,
            "resolution": resolve_req.resolution,
            "resolved_by": resolve_req.resolved_by,
        }

    def register_soft_undo(self, action_id: str, revert_fn_payload: Dict[str, Any]):
        with self._undo_lock:
            self.undo_stack.append({
                "action_id": action_id,
                "revert_payload": revert_fn_payload,
                "timestamp": datetime.now(timezone.utc),
            })

    def pop_undo(self) -> Optional[Dict[str, Any]]:
        with self._undo_lock:
            if self.undo_stack:
                return self.undo_stack.pop()
            return None


permission_engine = PermissionEngine()
