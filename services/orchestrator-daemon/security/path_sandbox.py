"""
Path & Directory Sandboxing
Restricts filesystem modifications to approved project workspace boundaries.
"""
import os
import tempfile
from typing import List, Optional

SYSTEM_RESTRICTED_PREFIXES = [
    os.path.normpath(r"C:\Windows"),
    os.path.normpath(r"C:\Program Files"),
    os.path.normpath(r"C:\Program Files (x86)"),
    os.path.normpath(os.path.expanduser(r"~\AppData")),
    os.path.normpath(os.path.expanduser(r"~\.ssh")),
]


def _is_within(target: str, root: str) -> bool:
    """Return True when `target` equals or resides inside `root` (case-insensitive on Windows)."""
    norm_target = os.path.normcase(os.path.abspath(target))
    norm_root = os.path.normcase(os.path.abspath(root))
    try:
        return os.path.commonpath([norm_target, norm_root]) == norm_root
    except ValueError:
        # Different drive letters on Windows
        return False


class PathSandbox:
    def __init__(self, allowed_roots: Optional[List[str]] = None, allow_temp: bool = False):
        self.allow_temp = bool(allow_temp)
        if allowed_roots:
            self.allowed_roots = [os.path.abspath(p) for p in allowed_roots]
        else:
            # Default to current user desktop & projects
            self.allowed_roots = [
                os.path.abspath(os.path.expanduser(r"~\OneDrive\Desktop\CS_Projects")),
                os.path.abspath(os.path.expanduser(r"~\CS_Projects")),
                os.path.abspath("."),
            ]

    def add_allowed_root(self, path: str):
        self.allowed_roots.append(os.path.abspath(path))

    def is_path_safe(self, target_path: str, is_write: bool = False) -> bool:
        abs_target = os.path.abspath(target_path)
        temp_root = os.path.abspath(tempfile.gettempdir())
        in_allowed_temp = self.allow_temp and _is_within(abs_target, temp_root)

        # 1. Block known critical system paths unconditionally (unless explicitly allow_temp inside tempdir)
        if not in_allowed_temp:
            for restricted in SYSTEM_RESTRICTED_PREFIXES:
                if _is_within(abs_target, restricted):
                    return False

        # 2. For write operations, ensure it resides within an allowed root
        if is_write:
            return any(_is_within(abs_target, root) for root in self.allowed_roots)

        return True


sandbox = PathSandbox()
