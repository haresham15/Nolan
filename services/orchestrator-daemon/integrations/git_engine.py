"""
Live Git Diff & Repository Engine
Generates unified diffs, inspects branch commits, and manages staging rollback.
"""
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional


class GitEngine:
    def __init__(self, repo_path: Optional[str] = None):
        self.repo_path = repo_path or str(Path(".").resolve())

    def get_diff(self, staged_only: bool = False) -> Dict[str, Any]:
        """Returns the current git diff of the working tree."""
        cmd = ["git", "diff"]
        if staged_only:
            cmd.append("--cached")

        try:
            proc = subprocess.run(cmd, cwd=self.repo_path, capture_output=True, text=True, timeout=5)
            diff_text = proc.stdout
            lines = diff_text.split("\n")
            additions = sum(1 for l in lines if l.startswith("+") and not l.startswith("+++"))
            deletions = sum(1 for l in lines if l.startswith("-") and not l.startswith("---"))
            files_changed = set()
            for l in lines:
                if l.startswith("diff --git a/"):
                    parts = l.split(" ")
                    if len(parts) >= 3:
                        files_changed.add(parts[2].replace("a/", ""))

            return {
                "success": proc.returncode == 0,
                "has_diff": len(diff_text.strip()) > 0,
                "diff_text": diff_text,
                "files_changed": list(files_changed),
                "stats": {
                    "additions": additions,
                    "deletions": deletions,
                    "total_files": len(files_changed),
                },
            }
        except Exception as e:
            return {"success": False, "error": str(e), "diff_text": "", "files_changed": []}

    def get_recent_commits(self, limit: int = 5) -> List[Dict[str, str]]:
        """Returns list of recent commits with hash, author, and message."""
        try:
            proc = subprocess.run(
                ["git", "log", f"-n{limit}", "--pretty=format:%h|%an|%ar|%s"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=5
            )
            commits = []
            for line in proc.stdout.split("\n"):
                if "|" in line:
                    parts = line.split("|")
                    commits.append({
                        "hash": parts[0],
                        "author": parts[1],
                        "time_ago": parts[2],
                        "message": parts[3],
                    })
            return commits
        except Exception:
            return []

    def revert_working_tree(self) -> Dict[str, Any]:
        """Restores modified uncommitted files (Tier-1 Soft Revert)."""
        try:
            proc = subprocess.run(["git", "checkout", "."], cwd=self.repo_path, capture_output=True, text=True, timeout=5)
            return {"success": proc.returncode == 0, "message": "Restored working tree to clean HEAD."}
        except Exception as e:
            return {"success": False, "error": str(e)}


git_engine = GitEngine()
