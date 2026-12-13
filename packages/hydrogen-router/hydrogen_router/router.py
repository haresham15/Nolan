"""
Hydrogen v2 Tier-0 Semantic Cache, Skill/MCP Capability Selector,
Cascade Model Router & Token-Budget Orchestrator.
"""
import hashlib
import math
import re
import time
from collections import Counter, OrderedDict
from typing import Dict, Any, List, Optional, Tuple
from contracts.schemas import (
    ModelTarget,
    PermissionTier,
    DagExecutionGraph,
    DagTaskNode,
    NodeStatus,
)
from .ast_slicer import ast_slicer


# Guardrails from llm-router-and-semantic-caching:
# Never fuzzy-cache prompts with temporal deictics, negation flips, or high-entropy IDs
TEMPORAL_DEICTICS = {
    "today", "now", "latest", "current", "currently", "right now",
    "yesterday", "tomorrow", "tonight", "this morning", "recent",
}
NEGATION_TOKENS = {"not", "don't", "dont", "never", "except", "without", "cancel", "stop", "no"}
HIGH_ENTROPY_PAT = re.compile(r"\b[0-9a-f]{8,}\b|\b\d{4,}\b", re.IGNORECASE)


def _tokenize_ngrams(text: str) -> Counter:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    words = [w for w in cleaned.split() if w]
    grams: List[str] = list(words)
    for i in range(len(words) - 1):
        grams.append(f"{words[i]}_{words[i + 1]}")
    return Counter(grams)


def _cosine_similarity(c1: Counter, c2: Counter) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    if not common:
        return 0.0
    dot = sum(c1[k] * c2[k] for k in common)
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return dot / (n1 * n2)


class SemanticVectorCache:
    """
    Two-stage sub-8ms deterministic & semantic command cache with:
    1. Exact normalized hash gate + built-in deterministic smart-home/media routes.
    2. Semantic cosine-similarity vector gate (tau >= 0.92 default for dynamic responses)
       strictly guarded against temporal deictics, negation flips, and high-entropy IDs.
    3. Bounded LRU eviction + TTL expiration to prevent unbounded memory growth.
    """

    def __init__(self, max_entries: int = 256, similarity_threshold: float = 0.92, default_ttl_sec: int = 3600):
        self.max_entries = max_entries
        self.similarity_threshold = similarity_threshold
        self.default_ttl_sec = default_ttl_sec
        self.hits = 0
        self.misses = 0
        self.tokens_saved = 0

        self._exact_routes: Dict[str, Dict[str, Any]] = {
            "lights off": {
                "intent": "iot_toggle",
                "tool": "smart_home.set_lighting",
                "params": {"is_on": False},
                "tier": PermissionTier.TIER_0_SAFE,
            },
            "lights on": {
                "intent": "iot_toggle",
                "tool": "smart_home.set_lighting",
                "params": {"is_on": True, "brightness_pct": 80},
                "tier": PermissionTier.TIER_0_SAFE,
            },
            "coding mode": {
                "intent": "macro_protocol",
                "protocol": "PROTOCOL_02_DEEP_SPRINT",
                "tier": PermissionTier.TIER_0_SAFE,
            },
            "sleep mode": {
                "intent": "macro_protocol",
                "protocol": "PROTOCOL_08_NIGHT_SHUTDOWN",
                "tier": PermissionTier.TIER_0_SAFE,
            },
            "pause music": {
                "intent": "media_control",
                "tool": "creative_media.spotify_control",
                "params": {"action": "pause"},
                "tier": PermissionTier.TIER_0_SAFE,
            },
            "resume music": {
                "intent": "media_control",
                "tool": "creative_media.spotify_control",
                "params": {"action": "play"},
                "tier": PermissionTier.TIER_0_SAFE,
            },
        }
        # LRU store: hash_key -> {prompt, vec, value, expires_at, est_tokens}
        self._dynamic_cache: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()

    @staticmethod
    def _is_fuzzy_cacheable(prompt: str) -> bool:
        low = prompt.lower()
        words = set(re.findall(r"[a-z']+", low))
        if words & NEGATION_TOKENS:
            return False
        for td in TEMPORAL_DEICTICS:
            if re.search(rf"\b{re.escape(td)}\b", low):
                return False
        if HIGH_ENTROPY_PAT.search(low):
            return False
        return True

    @staticmethod
    def _hash_key(prompt: str, namespace: str = "default") -> str:
        norm = re.sub(r"\s+", " ", prompt.strip().lower())
        return hashlib.sha256(f"{namespace}:{norm}".encode("utf-8")).hexdigest()

    def store(self, prompt: str, value: Dict[str, Any], namespace: str = "default", ttl_sec: Optional[int] = None, est_tokens: int = 350) -> bool:
        if not prompt.strip():
            return False
        key = self._hash_key(prompt, namespace)
        now = time.time()
        entry = {
            "prompt": prompt,
            "namespace": namespace,
            "vec": _tokenize_ngrams(prompt),
            "value": value,
            "expires_at": now + (ttl_sec if ttl_sec is not None else self.default_ttl_sec),
            "est_tokens": est_tokens,
            "fuzzy_allowed": self._is_fuzzy_cacheable(prompt),
        }
        self._dynamic_cache[key] = entry
        self._dynamic_cache.move_to_end(key)
        while len(self._dynamic_cache) > self.max_entries:
            self._dynamic_cache.popitem(last=False)
        return True

    def check(self, prompt: str, namespace: str = "default") -> Optional[Dict[str, Any]]:
        cleaned = prompt.strip().lower()
        words = set(re.findall(r"[a-z']+", cleaned))
        # Stage 0: Built-in deterministic fast routes (guarded against negation flips!)
        if not (words & NEGATION_TOKENS):
            for key, val in self._exact_routes.items():
                if re.search(rf"\b{re.escape(key)}\b", cleaned):
                    self.hits += 1
                    self.tokens_saved += 250
                    return val

        now = time.time()
        # Evict expired entries lazily
        expired = [k for k, v in self._dynamic_cache.items() if v["expires_at"] <= now]
        for k in expired:
            del self._dynamic_cache[k]

        # Stage 1: Exact normalized SHA-256 hash lookup
        exact_key = self._hash_key(prompt, namespace)
        if exact_key in self._dynamic_cache:
            entry = self._dynamic_cache[exact_key]
            self._dynamic_cache.move_to_end(exact_key)
            self.hits += 1
            self.tokens_saved += entry["est_tokens"]
            return entry["value"]

        # Stage 2: Semantic cosine gate (only when safe against temporal/negation false positives)
        if self._is_fuzzy_cacheable(prompt) and self._dynamic_cache:
            query_vec = _tokenize_ngrams(prompt)
            best_score = 0.0
            best_key = None
            for k, entry in self._dynamic_cache.items():
                if entry["namespace"] != namespace or not entry["fuzzy_allowed"]:
                    continue
                score = _cosine_similarity(query_vec, entry["vec"])
                if score > best_score:
                    best_score = score
                    best_key = k
            if best_key and best_score >= self.similarity_threshold:
                entry = self._dynamic_cache[best_key]
                self._dynamic_cache.move_to_end(best_key)
                self.hits += 1
                self.tokens_saved += entry["est_tokens"]
                return entry["value"]

        self.misses += 1
        return None

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": round((self.hits / total) * 100, 1) if total else 0.0,
            "entries": len(self._dynamic_cache),
            "tokens_saved_estimate": self.tokens_saved,
        }


# Minimal Skill & MCP capability map so Hydrogen sends only relevant tools per node
DOMAIN_CAPABILITY_MAP: Dict[str, Dict[str, List[str]]] = {
    "engineering": {
        "mcps": ["mcp-antigravity", "mcp-claude-code", "mcp-devtools"],
        "skills": ["tokless", "codegraph", "jarvis-ship-readiness", "systematic-debugging"],
    },
    "academic": {
        "mcps": ["mcp-academic-split", "mcp-chatgpt", "mcp-workspace"],
        "skills": ["academic-and-podcast-synthesizer", "jarvis-commitment-ledger"],
    },
    "iot": {
        "mcps": ["mcp-smart-home", "mcp-creative-media"],
        "skills": [],
    },
    "autonomy": {
        "mcps": ["mcp-siri-bridge", "mcp-devtools", "mcp-workspace"],
        "skills": ["jarvis-daily-brief", "jarvis-inbox-triage", "jarvis-weekly-review", "jarvis-commitment-ledger"],
    },
    "system": {
        "mcps": ["mcp-devtools", "mcp-creative-media"],
        "skills": ["jarvis-recovery-runbook"],
    },
    "conversational": {
        "mcps": ["mcp-antigravity"],
        "skills": ["jarvis-daily-brief"],
    },
}


class HydrogenRouter:
    """
    Hydrogen v2 Delegation & Usage-Optimization Router.
    - Sub-10ms triage + two-stage semantic cache (0 LLM tokens on cache hits)
    - Minimal Skill & MCP capability selection (prevents tool-schema bloat)
    - Cascade & budget-aware model tiering (Hydrogen -> Flash -> Argon/Claude)
    - Automatic AST code/diff slicing before frontier model dispatch
    """

    def __init__(self):
        self.cache = SemanticVectorCache()
        self.degraded_budget_mode = False
        self.homelab_available = False
        self.routing_policy = "LOCAL_FIRST"  # LOCAL_FIRST | HYBRID_BALANCED | CLOUD_ONLY

    def set_budget_degraded(self, degraded: bool):
        self.degraded_budget_mode = degraded

    def set_homelab_state(self, available: bool, policy: str = "LOCAL_FIRST"):
        self.homelab_available = available
        self.routing_policy = policy

    def _should_use_homelab_for_domain(self, domain: str) -> bool:
        if not self.homelab_available or self.routing_policy == "CLOUD_ONLY":
            return False
        if self.routing_policy == "HYBRID_BALANCED" and domain in {"engineering", "architecture"}:
            return False
        return True

    def select_capabilities(self, domain: str) -> Dict[str, List[str]]:
        return DOMAIN_CAPABILITY_MAP.get(domain, DOMAIN_CAPABILITY_MAP["conversational"])

    def triage_intent(self, prompt: str, budget_degraded: Optional[bool] = None) -> Dict[str, Any]:
        """
        Classifies prompt across domain, complexity, minimal MCP/skill subset, and target models.
        """
        start = time.perf_counter()
        prompt_lower = prompt.lower()
        is_degraded = self.degraded_budget_mode if budget_degraded is None else budget_degraded

        # Check semantic cache first (0 tokens)
        cached = self.cache.check(prompt_lower)
        if cached:
            return {
                "cached": True,
                "domain": "cache_hit",
                "complexity": 1,
                "action": cached,
                "capabilities": {"mcps": [], "skills": []},
                "cascade_tier": 0,
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            }

        def _has_any(terms: List[str]) -> bool:
            return any(re.search(rf"\b{re.escape(t)}\b", prompt_lower) for t in terms)

        is_academic = _has_any([
            "canvas", "syllabus", "essay", "rubric", "reading", "course", "assignment", "quiz", "homework"
        ])
        is_engineering = _has_any([
            "code", "refactor", "bug", "implement", "fastapi", "tauri", "next.js", "pr", "github", "test", "tests", "schema", "component", "hook", "typescript"
        ])
        is_iot = _has_any([
            "light", "lights", "brightness", "kelvin", "scene", "desk", "room", "temperature", "plug", "fan", "audio output"
        ])
        is_autonomy = _has_any([
            "notify", "call me", "phone call", "schedule", "cron", "briefing", "inbox", "triage", "watcher", "away mode", "alert me"
        ])
        is_system = _has_any([
            "kill", "port", "docker", "status", "vram", "cpu", "memory", "battery", "disk"
        ])

        # Micro-edit heuristic: small targeted fixes go straight to fast Tier-1 AGY_FLASH instead of 4-node frontier DAG
        is_micro_edit = (
            len(prompt) < 140
            and any(k in prompt_lower for k in ["typo", "lint", "format", "rename", "color", "tailwind", "padding", "css", "margin"])
            and not any(k in prompt_lower for k in ["refactor", "architect", "implement", "build", "schema", "test"])
        )

        use_homelab = False
        if is_academic:
            domain = "academic"
            complexity = 7
            cascade_tier = 1 if is_degraded else 2
            use_homelab = self._should_use_homelab_for_domain(domain)
            models = [ModelTarget.HOMELAB_QWEN] if use_homelab else ([ModelTarget.AGY_FLASH] if is_degraded else [ModelTarget.GEMINI_PRO, ModelTarget.CHATGPT])
        elif is_micro_edit:
            domain = "engineering_micro"
            complexity = 4
            cascade_tier = 1
            models = [ModelTarget.AGY_FLASH]
        elif is_engineering:
            domain = "engineering"
            complexity = 8
            cascade_tier = 1 if is_degraded else 2
            use_homelab = self._should_use_homelab_for_domain(domain)
            models = [ModelTarget.HOMELAB_QWEN] if use_homelab else ([ModelTarget.AGY_FLASH] if is_degraded else [ModelTarget.ARGON, ModelTarget.CLAUDE, ModelTarget.AGY_FLASH])
        elif is_autonomy:
            domain = "autonomy"
            complexity = 4
            cascade_tier = 1
            use_homelab = self._should_use_homelab_for_domain(domain)
            models = [ModelTarget.HOMELAB_QWEN] if use_homelab else [ModelTarget.HYDROGEN, ModelTarget.AGY_FLASH]
        elif is_iot:
            domain = "iot"
            complexity = 2
            cascade_tier = 0
            models = [ModelTarget.HYDROGEN]
        elif is_system:
            domain = "system"
            complexity = 3
            cascade_tier = 0
            models = [ModelTarget.HYDROGEN]
        else:
            domain = "conversational"
            complexity = 3
            cascade_tier = 1 if is_degraded else 2
            use_homelab = self._should_use_homelab_for_domain(domain)
            models = [ModelTarget.HOMELAB_QWEN] if use_homelab else ([ModelTarget.AGY_FLASH] if is_degraded else [ModelTarget.ARGON])

        caps = self.select_capabilities("engineering" if domain == "engineering_micro" else domain)
        return {
            "cached": False,
            "domain": domain,
            "complexity": complexity,
            "cascade_tier": cascade_tier,
            "recommended_models": models,
            "worker_node": "HOMELAB_QWEN" if use_homelab else ("LOCAL_PC" if cascade_tier == 0 else "CLOUD"),
            "routing_policy": self.routing_policy,
            "capabilities": caps,
            "budget_degraded": is_degraded,
            "latency_ms": round(max(0.5, (time.perf_counter() - start) * 1000), 2),
        }

    def decompose_into_dag(self, prompt: str, session_id: str, budget_degraded: Optional[bool] = None) -> DagExecutionGraph:
        """
        Constructs a Directed Acyclic Graph (DAG) for parallel/staged execution,
        embedding minimal MCP/skill hints per node to reduce token usage.
        """
        start_time = time.perf_counter()
        triage = self.triage_intent(prompt, budget_degraded=budget_degraded)
        graph = DagExecutionGraph(session_id=session_id, prompt=prompt)

        domain = triage["domain"]
        caps = triage.get("capabilities", {"mcps": [], "skills": []})

        if triage["cached"]:
            action = triage["action"]
            node = DagTaskNode(
                node_id="cache_01",
                title=f"Execute deterministic action: {action.get('intent', 'cached_response')}",
                model_target=ModelTarget.HYDROGEN,
                status=NodeStatus.QUEUED,
                permission_tier=action.get("tier", PermissionTier.TIER_0_SAFE),
                input_payload={**action, "cache_hit": True},
            )
            graph.nodes.append(node)

        elif domain == "engineering_micro":
            node_flash = DagTaskNode(
                node_id="eng_micro_01",
                title="Fast Micro-Edit & Lint Polish (Gemini Flash on agy)",
                model_target=ModelTarget.AGY_FLASH,
                dependencies=[],
                permission_tier=PermissionTier.TIER_1_SOFT,
                input_payload={"prompt": prompt, "task": "micro_edit", "capabilities": caps},
            )
            graph.nodes.append(node_flash)

        elif domain == "engineering":
            if triage.get("budget_degraded"):
                graph.nodes.append(
                    DagTaskNode(
                        node_id="eng_budget_01",
                        title="Budget-Constrained Triage & Patch Plan (Gemini Flash)",
                        model_target=ModelTarget.AGY_FLASH,
                        dependencies=[],
                        permission_tier=PermissionTier.TIER_1_SOFT,
                        input_payload={"prompt": prompt, "task": "budget_engineering_plan", "capabilities": caps},
                    )
                )
            else:
                node_argon = DagTaskNode(
                    node_id="eng_01_spec",
                    title="System Design & Architecture Plan (Argon)",
                    model_target=ModelTarget.ARGON,
                    dependencies=[],
                    permission_tier=PermissionTier.TIER_0_SAFE,
                    input_payload={"prompt": prompt, "task": "architectural_blueprint", "capabilities": caps},
                )
                node_claude = DagTaskNode(
                    node_id="eng_02_impl",
                    title="Core Software Implementation (Claude)",
                    model_target=ModelTarget.CLAUDE,
                    dependencies=["eng_01_spec"],
                    permission_tier=PermissionTier.TIER_1_SOFT,
                    input_payload={"task": "core_code_generation", "capabilities": caps},
                )
                node_flash = DagTaskNode(
                    node_id="eng_03_polish",
                    title="Antigravity Micro-Edits & Style Wiring (Gemini Flash on agy)",
                    model_target=ModelTarget.AGY_FLASH,
                    dependencies=["eng_02_impl"],
                    permission_tier=PermissionTier.TIER_1_SOFT,
                    input_payload={"task": "micro_edits_and_lint", "capabilities": caps},
                )
                node_gate = DagTaskNode(
                    node_id="eng_04_gate",
                    title="Tier-2 Working Tree Permission Gate",
                    model_target=ModelTarget.HYDROGEN,
                    dependencies=["eng_03_polish"],
                    permission_tier=PermissionTier.TIER_2_AMBER,
                    input_payload={"task": "git_diff_approval"},
                )
                graph.nodes.extend([node_argon, node_claude, node_flash, node_gate])

        elif domain == "academic":
            if triage.get("budget_degraded"):
                graph.nodes.append(
                    DagTaskNode(
                        node_id="acad_budget_01",
                        title="Budget-Constrained Academic Summary (Gemini Flash)",
                        model_target=ModelTarget.AGY_FLASH,
                        dependencies=[],
                        permission_tier=PermissionTier.TIER_0_SAFE,
                        input_payload={"task": "budget_academic_summary", "prompt": prompt, "capabilities": caps},
                    )
                )
            else:
                node_gemini = DagTaskNode(
                    node_id="acad_01_gemini",
                    title="Reading & Rubric Grounding (Gemini Pro)",
                    model_target=ModelTarget.GEMINI_PRO,
                    dependencies=[],
                    permission_tier=PermissionTier.TIER_0_SAFE,
                    input_payload={"task": "context_synthesis", "prompt": prompt, "capabilities": caps},
                )
                node_chatgpt = DagTaskNode(
                    node_id="acad_02_chatgpt",
                    title="Outline & Analytical Angle (ChatGPT)",
                    model_target=ModelTarget.CHATGPT,
                    dependencies=[],
                    permission_tier=PermissionTier.TIER_0_SAFE,
                    input_payload={"task": "structural_outline", "prompt": prompt, "capabilities": caps},
                )
                node_merge = DagTaskNode(
                    node_id="acad_03_synthesis",
                    title="Cross-Verification & Unified Synthesis (Hydrogen)",
                    model_target=ModelTarget.HYDROGEN,
                    dependencies=["acad_01_gemini", "acad_02_chatgpt"],
                    permission_tier=PermissionTier.TIER_0_SAFE,
                    input_payload={"task": "merge_and_verify"},
                )
                graph.nodes.extend([node_gemini, node_chatgpt, node_merge])

        elif domain == "system":
            graph.nodes.append(
                DagTaskNode(
                    node_id="sys_01_inspect",
                    title="Local System & Telemetry Inspection (Hydrogen)",
                    model_target=ModelTarget.HYDROGEN,
                    dependencies=[],
                    permission_tier=PermissionTier.TIER_0_SAFE,
                    input_payload={"prompt": prompt, "domain": "system", "capabilities": caps},
                )
            )

        elif domain == "autonomy":
            node_auto = DagTaskNode(
                node_id="auto_01_triage",
                title="Autonomous Hook / Briefing Dispatch (Hydrogen)",
                model_target=ModelTarget.HYDROGEN,
                dependencies=[],
                permission_tier=PermissionTier.TIER_0_SAFE,
                input_payload={"prompt": prompt, "domain": "autonomy", "capabilities": caps},
            )
            graph.nodes.append(node_auto)

        elif domain == "iot":
            node_iot = DagTaskNode(
                node_id="iot_01_dispatch",
                title="Local Smart Home Dispatch",
                model_target=ModelTarget.HYDROGEN,
                dependencies=[],
                permission_tier=PermissionTier.TIER_0_SAFE,
                input_payload={"prompt": prompt, "domain": "smart_home", "capabilities": caps},
            )
            graph.nodes.append(node_iot)

        else:
            node_general = DagTaskNode(
                node_id="gen_01_exec",
                title="Direct Assistant Response",
                model_target=ModelTarget.AGY_FLASH if triage.get("budget_degraded") else ModelTarget.ARGON,
                dependencies=[],
                permission_tier=PermissionTier.TIER_0_SAFE,
                input_payload={"prompt": prompt, "capabilities": caps},
            )
            graph.nodes.append(node_general)

        graph.execution_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return graph

    def compress_context(
        self,
        text: str,
        max_chars: int = 4000,
        language: Optional[str] = None,
        target_symbols: Optional[List[str]] = None,
    ) -> str:
        """
        Token-compression utility: applies AST slicing for Python/TS code or diff compression
        for unified diffs, otherwise strips redundant whitespace/boilerplate.
        """
        if not text:
            return ""
        if language == "python":
            sliced = ast_slicer.slice_python(text, target_symbols=target_symbols)
            if sliced.get("success"):
                text = sliced["compressed_code"]
        elif language in ("typescript", "ts", "tsx", "javascript", "js"):
            sliced = ast_slicer.slice_typescript(text, target_symbols=target_symbols)
            if sliced.get("success"):
                text = sliced["compressed_code"]
        elif "diff --git " in text:
            text = ast_slicer.compress_diff(text, max_chars=max_chars)

        # Preserve leading indentation so Python/YAML/code blocks remain syntactically valid
        lines = [line.rstrip() for line in text.split("\n") if line.strip()]
        condensed = "\n".join(lines)
        if len(condensed) > max_chars:
            return condensed[:max_chars] + "\n...[Context compressed by Hydrogen]..."
        return condensed
