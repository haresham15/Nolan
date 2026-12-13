"""
Shared Blackboard Artifact Vault (N.O.L.A.N. v3.1)
- Resolves and sandboxes `workspace://artifacts/<thread_id>/<name>` URIs strictly under `<root>/artifacts/`
- Rejects any path-traversal, drive-letter, or root-escaping access with ValueError
- Supports JSON payloads, text/diff patches, and binary / binary path references (screenshots, proxy videos)
- Persists artifact index metadata to SQLite (`blackboard_artifacts`)
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from database.db import LocalDatabase, db

URI_PREFIX = "workspace://artifacts/"
BINARY_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".mp4", ".mov", ".webm", ".bin"}
_UNSET = object()


class BlackboardVault:
    """Sandboxed shared artifact store keyed by `workspace://artifacts/<thread_id>/<name>`."""

    def __init__(self, root_dir: Optional[Path] = None, database: Any = _UNSET):
        if root_dir is None:
            self.root_dir = Path(__file__).resolve().parent.parent
            default_db: Any = db
        else:
            self.root_dir = Path(root_dir).resolve()
            default_db = LocalDatabase(db_path=str(self.root_dir / ".blackboard_index.db"))

        self.artifacts_root = (self.root_dir / "artifacts").resolve()
        self.db = default_db if database is _UNSET else database
        self._index: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _validate_thread_id(thread_id: str) -> str:
        if not isinstance(thread_id, str) or not thread_id.strip():
            raise ValueError("thread_id must be a non-empty string.")
        cleaned = thread_id.strip()
        if "\x00" in cleaned or "/" in cleaned or "\\" in cleaned or ":" in cleaned or cleaned in {".", ".."}:
            raise ValueError(f"Invalid thread_id for blackboard artifact: {thread_id!r}")
        return cleaned

    @staticmethod
    def _validate_relative_name(name: str) -> List[str]:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Artifact name must be a non-empty string.")
        if "\x00" in name or ":" in name or name.startswith(("/", "\\")):
            raise ValueError(f"Invalid artifact name (absolute/drive paths disallowed): {name!r}")
        parts = name.replace("\\", "/").split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise ValueError(f"Path traversal or empty segment disallowed in artifact name: {name!r}")
        return parts

    def _resolve_target(self, thread_id: str, name: str) -> Tuple[str, str, str, Path]:
        safe_thread = self._validate_thread_id(thread_id)
        parts = self._validate_relative_name(name)
        safe_name = "/".join(parts)

        thread_dir = (self.artifacts_root / safe_thread).resolve()
        if not thread_dir.is_relative_to(self.artifacts_root) or thread_dir == self.artifacts_root:
            raise ValueError(f"Thread directory escapes blackboard root: {thread_id!r}")

        target = (thread_dir / Path(*parts)).resolve()
        if not target.is_relative_to(thread_dir) or target == thread_dir:
            raise ValueError(f"Artifact path escapes thread sandbox: {name!r}")

        uri = f"{URI_PREFIX}{safe_thread}/{safe_name}"
        return uri, safe_thread, safe_name, target

    def resolve_uri(self, uri: str) -> Tuple[str, str, str, Path]:
        if not isinstance(uri, str) or not uri.startswith(URI_PREFIX):
            raise ValueError(f"Blackboard URI must start with '{URI_PREFIX}': {uri!r}")
        rel = uri[len(URI_PREFIX):]
        if not rel or "\x00" in rel or ":" in rel or rel.startswith(("/", "\\")):
            raise ValueError(f"Invalid blackboard URI: {uri!r}")
        parts = rel.replace("\\", "/").split("/")
        if len(parts) < 2 or any(part in {"", ".", ".."} for part in parts):
            raise ValueError(f"Invalid or escaping blackboard URI: {uri!r}")
        return self._resolve_target(parts[0], "/".join(parts[1:]))

    def write_artifact(
        self,
        thread_id: str,
        name: str,
        artifact_type: str,
        content: Any,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        uri, safe_thread, safe_name, target = self._resolve_target(thread_id, name)
        target.parent.mkdir(parents=True, exist_ok=True)

        meta = dict(metadata or {})
        if isinstance(content, (bytes, bytearray)):
            target.write_bytes(bytes(content))
            meta["_format"] = "binary"
            meta.setdefault("binary_path", str(target))
        elif isinstance(content, Path):
            payload = {"binary_path": str(content)}
            target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            meta["_format"] = "json"
            meta.setdefault("binary_path", str(content))
        elif isinstance(content, str):
            target.write_text(content, encoding="utf-8")
            meta["_format"] = "text"
        else:
            target.write_text(json.dumps(content, indent=2, default=str), encoding="utf-8")
            meta["_format"] = "json"
            if isinstance(content, dict) and isinstance(content.get("binary_path"), str):
                meta.setdefault("binary_path", content["binary_path"])

        record = {
            "uri": uri,
            "thread_id": safe_thread,
            "name": safe_name,
            "artifact_type": artifact_type,
            "file_path": str(target),
            "size_bytes": target.stat().st_size,
            "metadata": meta,
        }
        self._index[uri] = record

        if self.db is not None:
            self.db.save_blackboard_artifact(
                uri=uri,
                thread_id=safe_thread,
                artifact_type=artifact_type,
                file_path=str(target),
                metadata=meta,
            )

        return record

    def _lookup_record(self, uri: str, thread_id: str) -> Optional[Dict[str, Any]]:
        if uri in self._index:
            return self._index[uri]
        if self.db is not None:
            if hasattr(self.db, "get_blackboard_artifact"):
                return self.db.get_blackboard_artifact(uri)
            for item in self.db.list_blackboard_artifacts(thread_id=thread_id, limit=100000):
                if item.get("uri") == uri:
                    return item
        return None

    def read_artifact(self, uri: str) -> Dict[str, Any]:
        canonical_uri, safe_thread, safe_name, target = self.resolve_uri(uri)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"Blackboard artifact not found: {canonical_uri}")

        record = self._lookup_record(canonical_uri, safe_thread) or {}
        meta = dict(record.get("metadata") or {})
        artifact_type = record.get("artifact_type") or "unknown"
        fmt = meta.get("_format")

        if fmt == "binary" or (fmt is None and target.suffix.lower() in BINARY_EXTENSIONS):
            data: Any = target.read_bytes()
            text_val: Optional[str] = None
        elif fmt == "json" or (fmt is None and target.suffix.lower() == ".json"):
            text_val = target.read_text(encoding="utf-8")
            data = json.loads(text_val)
        else:
            text_val = target.read_text(encoding="utf-8")
            data = text_val

        return {
            "uri": canonical_uri,
            "thread_id": safe_thread,
            "name": safe_name,
            "artifact_type": artifact_type,
            "file_path": str(target),
            "size_bytes": target.stat().st_size,
            "data": data,
            "text": text_val,
            "metadata": meta,
        }

    def list_thread_artifacts(self, thread_id: str, limit: int = 10000) -> List[Dict[str, Any]]:
        safe_thread = self._validate_thread_id(thread_id)
        if self.db is not None:
            return self.db.list_blackboard_artifacts(thread_id=safe_thread, limit=limit)

        items = [dict(rec) for rec in self._index.values() if rec.get("thread_id") == safe_thread]
        if items:
            return items

        thread_dir = (self.artifacts_root / safe_thread).resolve()
        if not thread_dir.exists() or not thread_dir.is_dir():
            return []

        discovered: List[Dict[str, Any]] = []
        for path in sorted(thread_dir.rglob("*")):
            if path.is_file():
                rel = path.relative_to(thread_dir).as_posix()
                discovered.append(
                    {
                        "uri": f"{URI_PREFIX}{safe_thread}/{rel}",
                        "thread_id": safe_thread,
                        "artifact_type": "unknown",
                        "file_path": str(path),
                        "metadata": {},
                    }
                )
        return discovered


blackboard_vault = BlackboardVault()
