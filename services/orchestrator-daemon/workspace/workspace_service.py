"""
Project J.A.R.V.I.S. — Workspace & Organization Service
Provides Antigravity-style file tree exploration, artifact vault indexing,
git dirty state tracking, academic Canvas course models, and IoT zone definitions.
"""
from pathlib import Path
import os
import json
import subprocess
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

IGNORED_DIRS = {
    ".git",
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    ".turbo",
    "out",
    ".venv",
    "coverage",
    ".system_generated",
}

LANGUAGE_MAP = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".py": "python",
    ".json": "json",
    ".md": "markdown",
    ".markdown": "markdown",
    ".rs": "rust",
    ".css": "css",
    ".scss": "scss",
    ".sql": "sql",
    ".ps1": "powershell",
    ".sh": "shell",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".html": "html",
    ".toml": "toml",
}


class WorkspaceService:
    def __init__(self, root_dir: Optional[Path] = None):
        if root_dir is None:
            # Default to the CustomJarvisConnector repository root
            current_dir = Path(__file__).parent.resolve()
            # services/orchestrator-daemon/workspace -> 3 levels up to root
            self.root_dir = current_dir.parent.parent.parent.resolve()
        else:
            self.root_dir = Path(root_dir).resolve()

    def get_git_status_map(self) -> Dict[str, str]:
        """
        Executes git status --porcelain and returns a mapping of relative file path -> status code ('M', 'U', 'A').
        """
        status_map: Dict[str, str] = {}
        try:
            res = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=str(self.root_dir),
                capture_output=True,
                text=True,
                timeout=5,
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    if len(line) >= 4:
                        status_code = line[:2].strip()
                        file_path = line[3:].strip()
                        # Normalize Windows backslashes
                        norm_path = file_path.replace("\\", "/")
                        if "M" in status_code:
                            status_map[norm_path] = "M"
                        elif "??" in status_code:
                            status_map[norm_path] = "U"
                        elif "A" in status_code:
                            status_map[norm_path] = "A"
                        else:
                            status_map[norm_path] = status_code
        except Exception:
            pass
        return status_map

    def get_file_tree(self, subpath: str = "", max_depth: int = 4) -> Dict[str, Any]:
        """
        Recursively builds a tree representing files and directories in the workspace.
        """
        base_path = (self.root_dir / subpath).resolve()
        if not str(base_path).startswith(str(self.root_dir)):
            raise ValueError("Target path escapes workspace root.")

        git_statuses = self.get_git_status_map()

        def build_node(current_path: Path, current_depth: int) -> Optional[Dict[str, Any]]:
            name = current_path.name
            if name in IGNORED_DIRS:
                return None

            rel_path = current_path.relative_to(self.root_dir).as_posix()

            if current_path.is_dir():
                if current_depth > max_depth:
                    return None

                children = []
                try:
                    entries = sorted(
                        list(current_path.iterdir()),
                        key=lambda p: (not p.is_dir(), p.name.lower())
                    )
                    for entry in entries:
                        child_node = build_node(entry, current_depth + 1)
                        if child_node is not None:
                            children.append(child_node)
                except PermissionError:
                    pass

                return {
                    "name": name or "CustomJarvisConnector",
                    "path": rel_path if rel_path != "." else "",
                    "type": "directory",
                    "children": children,
                }
            else:
                ext = current_path.suffix.lower()
                git_status = git_statuses.get(rel_path)
                try:
                    size = current_path.stat().st_size
                    mtime = datetime.fromtimestamp(current_path.stat().st_mtime, tz=timezone.utc).isoformat()
                except Exception:
                    size = 0
                    mtime = ""

                return {
                    "name": name,
                    "path": rel_path,
                    "type": "file",
                    "extension": ext,
                    "language": LANGUAGE_MAP.get(ext, "plaintext"),
                    "size_bytes": size,
                    "modified_iso": mtime,
                    "git_status": git_status,
                }

        tree = build_node(base_path, 0)
        return {
            "root_name": self.root_dir.name,
            "root_path": str(self.root_dir).replace("\\", "/"),
            "tree": tree,
        }

    def read_file_content(self, relative_path: str) -> Dict[str, Any]:
        """
        Safely reads file contents for the in-HUD syntax viewer.
        """
        clean_rel = relative_path.lstrip("/\\")
        target_path = (self.root_dir / clean_rel).resolve()

        if not str(target_path).startswith(str(self.root_dir)):
            raise PermissionError("Access denied: Path escapes workspace root.")

        if not target_path.exists() or not target_path.is_file():
            raise FileNotFoundError(f"File not found: {relative_path}")

        size = target_path.stat().st_size
        if size > 1024 * 1024:  # 1MB cap
            raise ValueError(f"File size exceeds 1MB preview limit ({size} bytes).")

        ext = target_path.suffix.lower()
        language = LANGUAGE_MAP.get(ext, "plaintext")

        try:
            content = target_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = target_path.read_text(encoding="latin-1")

        lines = content.splitlines()

        return {
            "path": clean_rel.replace("\\", "/"),
            "name": target_path.name,
            "extension": ext,
            "language": language,
            "size_bytes": size,
            "lines": len(lines),
            "content": content,
            "modified_iso": datetime.fromtimestamp(target_path.stat().st_mtime, tz=timezone.utc).isoformat(),
        }

    def list_artifacts(self) -> List[Dict[str, Any]]:
        """
        Curates key project deliverables, specifications, design tokens, and manifests.
        """
        candidates = [
            {
                "id": "art-prd",
                "title": "Master Product Requirements Document (PRD)",
                "category": "SPECIFICATION",
                "path": "docs/PRD.md",
                "description": "Comprehensive J.A.R.V.I.S. v1.0.0 architecture, multi-model matrix, and system invariants.",
                "badge": "Frontier Spec",
            },
            {
                "id": "art-tokens",
                "title": "DTCG 3-Tier Design Tokens",
                "category": "DESIGN",
                "path": "design/tokens.json",
                "description": "Deterministic OKLCH color relationships, Arc Cyan anchors, harmonic spacing, and physics spring constants.",
                "badge": "OKLCH Standard",
            },
            {
                "id": "art-siri",
                "title": "iOS Siri Shortcuts Voice Bridge",
                "category": "AUTOMATION",
                "path": "docs/siri_shortcuts/ask_jarvis_shortcut.json",
                "description": "Authenticated iOS Shortcuts definition sending voice transcripts & focus mode via HMAC-SHA256.",
                "badge": "Mobile Voice",
            },
            {
                "id": "art-lab3",
                "title": "CSE 3461 Network Lab 3 Deliverable",
                "category": "ACADEMIC",
                "path": "docs/academic/LAB_3.md",
                "description": "Multi-threaded async TCP socket server & RFC 793 3-way handshake Wireshark analysis report.",
                "badge": "IEEE Ready",
            },
            {
                "id": "art-schema",
                "title": "Core Database Architecture Schema",
                "category": "DATABASE",
                "path": "services/orchestrator-daemon/database/schema.sql",
                "description": "SQLite/pgvector schema for episodic memories, DAG executions, audit trails, and IoT cache.",
                "badge": "Persistence",
            },
            {
                "id": "art-contracts",
                "title": "Cross-Service TypeScript Contracts",
                "category": "CONTRACT",
                "path": "packages/contracts/src/index.ts",
                "description": "Zod & TypeScript schemas unifying Next.js HUD, Tauri desktop shell, and FastAPI daemon.",
                "badge": "Type Safety",
            },
            {
                "id": "art-wispr",
                "title": "Wispr Flow Context-Aware STT Engine",
                "category": "VOICE",
                "path": "packages/voice-pipeline/voice_pipeline/wispr_flow.py",
                "description": "Auto-editing voice pipeline with filler word stripping and active window context biasing.",
                "badge": "Voice AI",
            },
            {
                "id": "art-cli",
                "title": "J.A.R.V.I.S. PowerShell Desktop CLI",
                "category": "DESKTOP",
                "path": "jarvis.ps1",
                "description": "Windows CLI launcher managing background daemons, HUD, tests, and keyring credentials.",
                "badge": "CLI / Launcher",
            },
        ]

        artifacts = []
        for c in candidates:
            p = self.root_dir / c["path"]
            exists = p.exists()
            size = p.stat().st_size if exists else 0
            artifacts.append({
                **c,
                "exists": exists,
                "size_bytes": size,
                "size_formatted": f"{size / 1024:.1f} KB" if size >= 1024 else f"{size} B",
            })
        return artifacts

    def get_academic_courses(self) -> List[Dict[str, Any]]:
        """
        Returns structured university courses, upcoming assignments, and rubrics.
        """
        return [
            {
                "id": "cse-3461",
                "code": "CSE 3461",
                "title": "Computer Networking & Systems Architecture",
                "instructor": "Dr. Robert S.",
                "term": "Autumn 2026",
                "color_hue": 210,
                "assignments": [
                    {
                        "id": "cse3461-lab3",
                        "title": "Lab 3: Multi-Threaded TCP Socket & Handshake Analysis",
                        "due": "Tomorrow, 11:59 PM",
                        "status": "COMPLETED",
                        "artifact_path": "docs/academic/LAB_3.md",
                        "rubric_points": 100,
                        "rubric_items": [
                            {"name": "Async Socket Concurrency", "points": 30},
                            {"name": "Wireshark Packet Sequence Analysis", "points": 40},
                            {"name": "Error Handling & Connection Reset", "points": 30},
                        ],
                        "split_brain_ready": True,
                    },
                    {
                        "id": "cse3461-hw4",
                        "title": "Homework 4: BGP Routing & Autonomous Systems",
                        "due": "Nov 20, 2026",
                        "status": "IN_PROGRESS",
                        "rubric_points": 50,
                        "rubric_items": [
                            {"name": "Border Gateway Protocol Path Vector", "points": 25},
                            {"name": "Inter-AS vs Intra-AS Policy", "points": 25},
                        ],
                        "split_brain_ready": False,
                    },
                ],
            },
            {
                "id": "cse-3901",
                "code": "CSE 3901",
                "title": "Web Applications Architecture",
                "instructor": "Dr. Megan L.",
                "term": "Autumn 2026",
                "color_hue": 260,
                "assignments": [
                    {
                        "id": "cse3901-proj4",
                        "title": "Project 4: Real-time WebSocket HUD & State Streaming",
                        "due": "Nov 24, 2026",
                        "status": "IN_PROGRESS",
                        "artifact_path": "apps/hud-frontend",
                        "rubric_points": 100,
                        "rubric_items": [
                            {"name": "Next.js 15 App Router & React 19 State", "points": 35},
                            {"name": "FastAPI WebSocket Stream Telemetry", "points": 35},
                            {"name": "Framer Motion Physics & Jakob's Law Usability", "points": 30},
                        ],
                        "split_brain_ready": True,
                    },
                ],
            },
            {
                "id": "hist-3270",
                "code": "HIST 3270",
                "title": "Russian Cinema & Visual Rhetoric",
                "instructor": "Dr. Elena V.",
                "term": "Autumn 2026",
                "color_hue": 35,
                "assignments": [
                    {
                        "id": "hist3270-essay2",
                        "title": "Essay: Dialectical Montage in Battleship Potemkin",
                        "due": "Friday, 5:00 PM",
                        "status": "DRAFTING",
                        "rubric_points": 100,
                        "rubric_items": [
                            {"name": "Metric & Rhythmic Montage Collision", "points": 35},
                            {"name": "Soviet Historical Context (1925)", "points": 35},
                            {"name": "Cinematographic Evidence & Primary Citations", "points": 30},
                        ],
                        "split_brain_ready": True,
                    },
                ],
            },
        ]

    def get_smart_home_zones(self) -> List[Dict[str, Any]]:
        """
        Returns structured smart home rooms, lighting fixtures, and context scenes.
        """
        return [
            {
                "id": "zone-desk",
                "name": "Workstation / Desk",
                "icon": "Laptop",
                "active_scene": "Deep Sprint Protocol",
                "devices": [
                    {
                        "entity_id": "light.desk_lightbar",
                        "name": "Desk Arc Lightbar",
                        "is_on": True,
                        "brightness_pct": 85,
                        "kelvin": 5000,
                        "rgb_hex": "#38bdf8",
                        "type": "LIGHT",
                    },
                    {
                        "entity_id": "switch.desk_monitors",
                        "name": "Dual Studio Monitors",
                        "is_on": True,
                        "type": "SWITCH",
                    },
                ],
            },
            {
                "id": "zone-cinema",
                "name": "Studio / Cinema",
                "icon": "Film",
                "active_scene": "Cinema 6500K Bias",
                "devices": [
                    {
                        "entity_id": "light.monitor_bias",
                        "name": "Monitor Bias Ambient Light",
                        "is_on": False,
                        "brightness_pct": 10,
                        "kelvin": 6500,
                        "rgb_hex": "#dbeafe",
                        "type": "LIGHT",
                    },
                ],
            },
            {
                "id": "zone-bedroom",
                "name": "Bedroom & Sleep Hub",
                "icon": "Moon",
                "active_scene": "Night Wind-Down",
                "devices": [
                    {
                        "entity_id": "light.bedroom_amber",
                        "name": "Ambient Amber Glow Strip",
                        "is_on": False,
                        "brightness_pct": 15,
                        "kelvin": 2200,
                        "rgb_hex": "#fbbf24",
                        "type": "LIGHT",
                    },
                    {
                        "entity_id": "sensor.phone_battery",
                        "name": "iPhone 16 Pro Battery",
                        "value": "88% (Tailscale Online)",
                        "type": "SENSOR",
                    },
                ],
            },
        ]


    def _analyze_project_dir(self, p: Path) -> Dict[str, Any]:
        """Analyzes a project directory for git branch, dirty status, tech stack, and metadata."""
        is_active = str(p.resolve()).lower() == str(self.root_dir.resolve()).lower()
        branch = "none"
        is_dirty = False
        git_dir = p / ".git"

        if git_dir.exists():
            # Fast path: read .git/HEAD directly without spawning process (0ms)
            try:
                head_file = git_dir / "HEAD" if git_dir.is_dir() else None
                if head_file and head_file.exists():
                    txt = head_file.read_text(encoding="utf-8", errors="ignore").strip()
                    if txt.startswith("ref: refs/heads/"):
                        branch = txt[16:]
                    elif txt:
                        branch = txt[:7]
            except Exception:
                pass

            # Quick dirty status check
            if is_active:
                try:
                    s_proc = subprocess.run(
                        ["git", "status", "--porcelain"],
                        cwd=str(p),
                        capture_output=True,
                        text=True,
                        timeout=1,
                    )
                    is_dirty = bool(s_proc.stdout.strip())
                except Exception:
                    pass

        # Detect primary framework / tech stack
        stack_tags = []
        if (p / "package.json").exists():
            try:
                pkg_data = json.loads((p / "package.json").read_text(encoding="utf-8"))
                deps = {**pkg_data.get("dependencies", {}), **pkg_data.get("devDependencies", {})}
                if "next" in deps:
                    stack_tags.append("Next.js")
                elif "react" in deps:
                    stack_tags.append("React")
                elif "vue" in deps or "nuxt" in deps:
                    stack_tags.append("Vue")
                else:
                    stack_tags.append("Node.js")
                if "typescript" in deps or (p / "tsconfig.json").exists():
                    stack_tags.append("TypeScript")
            except Exception:
                stack_tags.append("JavaScript")

        if (p / "pyproject.toml").exists() or (p / "requirements.txt").exists() or any(p.glob("*.py")):
            if (p / "main.py").exists() or (p / "app.py").exists():
                stack_tags.append("Python/FastAPI")
            else:
                stack_tags.append("Python")

        if (p / "Cargo.toml").exists():
            stack_tags.append("Rust")

        if not stack_tags:
            stack_tags.append("Code")

        # Extract description
        description = ""
        if (p / "package.json").exists():
            try:
                pkg = json.loads((p / "package.json").read_text(encoding="utf-8"))
                description = pkg.get("description", "")
            except Exception:
                pass

        if not description and (p / "README.md").exists():
            try:
                for line in (p / "README.md").read_text(encoding="utf-8").splitlines():
                    cleaned = line.strip("# \t*")
                    if cleaned and not cleaned.startswith("[") and len(cleaned) > 10:
                        description = cleaned
                        break
            except Exception:
                pass

        if not description:
            description = f"Antigravity workspace ({' • '.join(stack_tags)})"

        stat = p.stat()
        mtime_iso = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

        return {
            "id": p.name.lower().replace(" ", "-"),
            "name": p.name,
            "path": str(p),
            "branch": branch,
            "is_dirty": is_dirty,
            "is_active": is_active,
            "tech_stack": stack_tags,
            "tech_stack_display": " / ".join(stack_tags),
            "description": description,
            "last_modified": mtime_iso,
            "last_modified_ts": stat.st_mtime,
        }

    def list_antigravity_projects(self) -> List[Dict[str, Any]]:
        """
        Scans real projects in CS_Projects directory and registered in ~/.gemini/projects.json.
        """
        import concurrent.futures

        projects_dir = self.root_dir.parent  # CS_Projects folder
        dirs_to_scan = []
        seen_paths = set()

        # 1. Projects in parent directory (CS_Projects)
        if projects_dir.exists() and projects_dir.is_dir():
            for p in sorted(projects_dir.iterdir(), key=lambda x: x.name.lower()):
                if p.is_dir() and not p.name.startswith("."):
                    dirs_to_scan.append(p)
                    seen_paths.add(str(p.resolve()).lower())

        # 2. Check ~/.gemini/projects.json for any extra projects registered in Antigravity
        gemini_proj_file = Path.home() / ".gemini" / "projects.json"
        if gemini_proj_file.exists():
            try:
                data = json.loads(gemini_proj_file.read_text(encoding="utf-8"))
                for path_str in data.get("projects", {}).keys():
                    p = Path(path_str)
                    if p.exists() and p.is_dir() and str(p.resolve()).lower() not in seen_paths:
                        dirs_to_scan.append(p)
                        seen_paths.add(str(p.resolve()).lower())
            except Exception:
                pass

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            discovered = list(executor.map(self._analyze_project_dir, dirs_to_scan))

        # Sort: active project first, then by last modified descending
        discovered.sort(key=lambda x: (not x["is_active"], -x["last_modified_ts"]))
        return discovered

    def set_active_workspace(self, target_path: str) -> Dict[str, Any]:
        """Switches active workspace root for the file tree and git diffs."""
        candidate = Path(target_path).resolve()
        if not candidate.exists() or not candidate.is_dir():
            raise FileNotFoundError(f"Project directory not found: {target_path}")
        self.root_dir = candidate
        return {
            "success": True,
            "active_path": str(self.root_dir),
            "project_name": self.root_dir.name,
            "status_map": self.get_git_status_map(),
        }

    def open_in_antigravity(self, target_path: str) -> Dict[str, Any]:
        """Launches Antigravity App or CLI on target project."""
        p = Path(target_path).resolve()
        if not p.exists():
            raise FileNotFoundError(f"Project path does not exist: {target_path}")
        try:
            # Try launching agy CLI or opening directory
            subprocess.Popen(
                ["cmd.exe", "/c", "start", "", str(p)],
                creationflags=0x08000000 if os.name == "nt" else 0,
            )
            return {"success": True, "launched": str(p)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_registered_repo_fleet(self) -> List[Dict[str, Any]]:
        """Maps N.O.L.A.N. v3.0 core repositories to local paths and SKILL.md playbooks."""
        projects_dir = self.root_dir.parent
        catalog = [
            {"id": "apexis", "name": "Apexis", "skill": "github-pr-triage", "domain": "dev"},
            {"id": "hareshmurugesan", "name": "hareshmurugesan.com", "skill": "github-pr-triage", "domain": "dev"},
            {"id": "osu-tamil-sangam", "name": "OSU Tamil Sangam", "skill": "tamil-sangam-release", "domain": "dev"},
            {"id": "philocracy", "name": "Philocracy", "skill": "github-pr-triage", "domain": "ops"},
            {"id": "aathi-iva-yarra", "name": "Scene: Aathi Iva Yarra", "skill": "davinci-ingest", "domain": "media"},
            {"id": "aethergate", "name": "AetherGate", "skill": "github-pr-triage", "domain": "dev"},
            {"id": "tempo-adhd", "name": "TempoADHDAssist", "skill": "github-pr-triage", "domain": "ops"},
        ]
        fleet: List[Dict[str, Any]] = []
        for item in catalog:
            candidate = projects_dir / item["name"]
            fleet.append({**item, "present_on_disk": candidate.exists(), "path": str(candidate)})
        return fleet


workspace_service = WorkspaceService()
