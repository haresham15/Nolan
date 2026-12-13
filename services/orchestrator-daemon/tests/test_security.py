"""
Tests for Secret Scrubber & Path Sandboxing
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from security import scrubber, sandbox
from security.secret_scrubber import REDACTION_MARKER


def test_secret_scrubber_aws_key():
    raw = "Deploying with access key AKIAIOSFODNN7EXAMPLE to S3"
    scrubbed, count = scrubber.scrub(raw)
    assert count == 1
    assert "AKIAIOSFODNN7EXAMPLE" not in scrubbed
    assert REDACTION_MARKER in scrubbed


def test_secret_scrubber_openai_key():
    raw = "OpenAI key sk-abcdef1234567890abcdef1234567890abcdef12 configured"
    scrubbed, count = scrubber.scrub(raw)
    assert count == 1
    assert "sk-" not in scrubbed
    assert REDACTION_MARKER in scrubbed


def test_secret_scrubber_env_var():
    raw = "DATABASE_URL='postgresql://user:my_secret_password_123@localhost/db'"
    scrubbed, count = scrubber.scrub(raw)
    assert "my_secret_password_123" not in scrubbed


def test_path_sandbox_blocks_windows():
    assert sandbox.is_path_safe(r"C:\Windows\System32\cmd.exe", is_write=True) is False
    assert sandbox.is_path_safe(r"C:\Program Files\App\config.json", is_write=True) is False


def test_path_sandbox_allows_workspace():
    # Relative path inside project is safe
    assert sandbox.is_path_safe("./docs/PRD.md", is_write=True) is True
