"""
Path & Directory Sandboxing
Restricts filesystem modifications to approved project workspace boundaries.
"""
import os
from pathlib import Path
from typing import List, Optional

SYSTEM_RESTRICTED_PREFIXES = [
    os.path.normpath(r"C:\Windows"),
    os.path.normpath(r"C:\Program Files"),
    os.path.normpath(r"C:\Program Files (x86)"),
    os.path.normpath(os.path.expanduser(r"~\AppData")),
    os.path.normpath(os.path.expanduser(r"~\.ssh")),
]


class PathSandbox:
    def __init__(self, allowed_roots: Optional[List[str]] = None):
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

        # 1. Block known critical system paths unconditionally
        for restricted in SYSTEM_RESTRICTED_PREFIXES:
            if abs_target.lower().startswith(restricted.lower()):
                return False

        # 2. For write operations, ensure it resides within an allowed root
        if is_write:
            return any(
                abs_target.lower().startswith(root.lower())
                for root in self.allowed_roots
            )

        return True


sandbox = PathSandbox()
