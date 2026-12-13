"""
Live Git Diff & Repository Engine
Generates unified diffs, inspects branch commits, and manages staging rollback.
"""
import shutil
import subprocess
import tempfile
import uuid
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

    @staticmethod
    def _is_safe_git_arg(value: str) -> bool:
        return bool(value) and not value.startswith("-")

    def create_snapshot_ref(self, label: str = "") -> Dict[str, Any]:
        """
        Creates a non-destructive dangling git stash commit object representing the
        current working tree without mutating HEAD, index, or the stash reflog.
        """
        cmd = ["git", "stash", "create"]
        safe_label = (label or "").strip().lstrip("-")
        if safe_label:
            cmd.append(safe_label)
        try:
            proc = subprocess.run(cmd, cwd=self.repo_path, capture_output=True, text=True, timeout=10)
            if proc.returncode != 0:
                return {
                    "success": False,
                    "ref": None,
                    "has_changes": False,
                    "error": proc.stderr.strip() or "git stash create failed",
                }
            ref = proc.stdout.strip()
            return {
                "success": True,
                "ref": ref or None,
                "has_changes": bool(ref),
                "label": safe_label,
            }
        except Exception as e:
            return {"success": False, "ref": None, "has_changes": False, "error": str(e)}

    def restore_snapshot_ref(self, ref: str) -> Dict[str, Any]:
        """
        Restores tracked working-tree files to the tree recorded by a snapshot/commit ref
        without altering branch pointers or causing stash merge conflicts.
        """
        clean_ref = (ref or "").strip()
        if not self._is_safe_git_arg(clean_ref):
            return {"success": False, "ref": clean_ref, "error": "Invalid git snapshot ref."}
        try:
            verify = subprocess.run(
                ["git", "rev-parse", "--verify", f"{clean_ref}^{{tree}}"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if verify.returncode != 0:
                return {
                    "success": False,
                    "ref": clean_ref,
                    "error": verify.stderr.strip() or f"Snapshot ref '{clean_ref}' not found.",
                }
            proc = subprocess.run(
                ["git", "restore", f"--source={clean_ref}", "--worktree", "--", "."],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode != 0:
                return {
                    "success": False,
                    "ref": clean_ref,
                    "error": proc.stderr.strip() or "git restore from snapshot ref failed",
                }
            return {"success": True, "ref": clean_ref}
        except Exception as e:
            return {"success": False, "ref": clean_ref, "error": str(e)}

    def create_temp_worktree(self, branch_or_ref: str = "HEAD", worktree_dir: Optional[str] = None) -> Dict[str, Any]:
        """Creates an isolated detached git worktree for speculative or time-travel verification."""
        clean_ref = (branch_or_ref or "HEAD").strip()
        if not self._is_safe_git_arg(clean_ref):
            return {"success": False, "error": "Invalid branch or ref for worktree."}
        target = (worktree_dir or str(Path(tempfile.gettempdir()) / f"nolan_wt_{uuid.uuid4().hex[:10]}")).strip()
        if not self._is_safe_git_arg(target):
            return {"success": False, "error": "Invalid worktree directory path."}
        try:
            proc = subprocess.run(
                ["git", "worktree", "add", "--detach", target, clean_ref],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode != 0:
                return {
                    "success": False,
                    "error": proc.stderr.strip() or "git worktree add failed",
                }
            return {"success": True, "worktree_path": target, "ref": clean_ref}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def remove_temp_worktree(self, worktree_path: str, force: bool = True) -> Dict[str, Any]:
        """Safely detaches and removes a temporary git worktree."""
        clean_path = (worktree_path or "").strip()
        if not clean_path or clean_path.startswith("-"):
            return {"success": False, "error": "Invalid worktree path."}
        cmd = ["git", "worktree", "remove"]
        if force:
            cmd.append("--force")
        cmd.append(clean_path)
        try:
            proc = subprocess.run(cmd, cwd=self.repo_path, capture_output=True, text=True, timeout=15)
            if proc.returncode != 0:
                return {
                    "success": False,
                    "worktree_path": clean_path,
                    "error": proc.stderr.strip() or "git worktree remove failed",
                }
            wt_p = Path(clean_path)
            if wt_p.exists():
                shutil.rmtree(wt_p, ignore_errors=True)
            return {"success": True, "worktree_path": clean_path}
        except Exception as e:
            return {"success": False, "worktree_path": clean_path, "error": str(e)}


git_engine = GitEngine()
