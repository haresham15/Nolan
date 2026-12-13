"""
Dynamic SKILL.md Semantic Router & Lazy Loader
- Scans `~/.nolan/skills/<skill-name>/SKILL.md` and repo-local `skills/<skill-name>/SKILL.md`
- Parses YAML frontmatter (`name`, `description`, `allowed_tools`, `required_mcps`)
- Lazy Loading: exposes compact metadata ONLY to Neon's planner prompt; injects full
  Markdown SOP body exclusively into the assigned Hydrogen worker context.
"""
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

try:
    import yaml
except ImportError:
    yaml = None


class SkillMetadata(BaseModel):
    name: str
    description: str
    allowed_tools: List[str] = Field(default_factory=list)
    required_mcps: List[str] = Field(default_factory=list)
    source_path: str = ""


class SkillDocument(BaseModel):
    metadata: SkillMetadata
    instructions_markdown: str


MAX_SKILL_FILE_BYTES = 128 * 1024  # 128 KB safety cap


def _parse_skill_file(path: Path, allowed_root: Optional[Path] = None) -> Optional[SkillDocument]:
    try:
        resolved = path.resolve()
        if allowed_root is not None and not str(resolved).startswith(str(allowed_root.resolve())):
            return None
        if resolved.stat().st_size > MAX_SKILL_FILE_BYTES:
            return None
        raw = resolved.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None

    frontmatter: Dict[str, Any] = {}
    body = raw.strip()

    match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)$", raw, re.DOTALL)
    if match:
        fm_raw, body_raw = match.group(1), match.group(2)
        body = body_raw.strip()
        if yaml is not None:
            try:
                loaded = yaml.safe_load(fm_raw)
                if isinstance(loaded, dict):
                    frontmatter = loaded
            except Exception:
                frontmatter = {}
        else:
            current_list_key: Optional[str] = None
            for line in fm_raw.splitlines():
                stripped = line.strip()
                if stripped.startswith("- ") and current_list_key:
                    frontmatter.setdefault(current_list_key, []).append(stripped[2:].strip().strip("\"'"))
                elif ":" in line:
                    k, v = line.split(":", 1)
                    key = k.strip()
                    val = v.strip().strip("\"'")
                    if val == "" or val == "[]":
                        frontmatter[key] = []
                        current_list_key = key
                    else:
                        frontmatter[key] = val
                        current_list_key = None

    name = str(frontmatter.get("name") or path.parent.name).strip()
    desc = str(frontmatter.get("description") or f"Skill workflow for {name}").strip()
    allowed_tools = frontmatter.get("allowed_tools") or []
    required_mcps = frontmatter.get("required_mcps") or []
    if isinstance(allowed_tools, str):
        allowed_tools = [t.strip() for t in allowed_tools.split(",") if t.strip()]
    if isinstance(required_mcps, str):
        required_mcps = [m.strip() for m in required_mcps.split(",") if m.strip()]

    meta = SkillMetadata(
        name=name,
        description=desc,
        allowed_tools=[str(t) for t in allowed_tools],
        required_mcps=[str(m) for m in required_mcps],
        source_path=str(path),
    )
    return SkillDocument(metadata=meta, instructions_markdown=body)


class SkillLoader:
    def __init__(self, extra_dirs: Optional[List[Path]] = None):
        repo_skills = Path(__file__).resolve().parent.parent / "skills"
        user_skills = Path.home() / ".nolan" / "skills"
        self.search_dirs: List[Path] = [repo_skills, user_skills]
        if extra_dirs:
            self.search_dirs.extend(extra_dirs)
        self._meta_cache: Dict[str, SkillMetadata] = {}
        self.refresh()

    def refresh(self) -> List[SkillMetadata]:
        self._meta_cache = {}
        for base in self.search_dirs:
            if not base.exists() or not base.is_dir():
                continue
            for skill_file in sorted(base.glob("*/SKILL.md")):
                doc = _parse_skill_file(skill_file, allowed_root=base)
                if doc:
                    # User ~/.nolan/skills overrides repo defaults on name collision
                    self._meta_cache[doc.metadata.name] = doc.metadata
        return list(self._meta_cache.values())

    def list_metadata(self) -> List[Dict[str, Any]]:
        """Metadata-only catalog embedded in Neon's planner context (token-efficient)."""
        return [m.model_dump() for m in self._meta_cache.values()]

    def load_full_skill(self, skill_name: str) -> Optional[SkillDocument]:
        """Lazy-loads full SKILL.md SOP body exclusively for the assigned Hydrogen worker."""
        meta = self._meta_cache.get(skill_name)
        if not meta or not meta.source_path:
            return None
        return _parse_skill_file(Path(meta.source_path))

    def match_skills(self, goal: str, top_k: int = 2) -> List[SkillMetadata]:
        """Fast token-overlap semantic router matching a user goal to relevant SKILL.md metadata."""
        goal_tokens = set(re.findall(r"[a-z0-9_-]{3,}", goal.lower()))
        if not goal_tokens:
            return []
        scored: List[tuple[int, SkillMetadata]] = []
        for meta in self._meta_cache.values():
            haystack = f"{meta.name} {meta.description}".lower()
            meta_tokens = set(re.findall(r"[a-z0-9_-]{3,}", haystack))
            overlap = len(goal_tokens & meta_tokens)
            if meta.name.lower() in goal.lower():
                overlap += 4
            if overlap >= 2:
                scored.append((overlap, meta))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [m for _, m in scored[:top_k]]


skill_loader = SkillLoader()
