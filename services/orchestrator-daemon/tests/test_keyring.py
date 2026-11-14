"""
Tests for Windows Keyring & DPAPI Encrypted Vault
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from security.keyring_bridge import WindowsKeyringBridge


def test_dpapi_vault_encryption_roundtrip(tmp_path):
    vault_file = tmp_path / "test_vault.enc"
    bridge = WindowsKeyringBridge(vault_path=vault_file)

    # Set secret
    bridge.set_secret("OPENAI_API_KEY", "sk-proj-test1234567890abcdef")
    assert bridge.get_secret("OPENAI_API_KEY") == "sk-proj-test1234567890abcdef"

    # Reload fresh bridge from disk
    bridge2 = WindowsKeyringBridge(vault_path=vault_file)
    assert bridge2.get_secret("OPENAI_API_KEY") == "sk-proj-test1234567890abcdef"

    # Ensure raw file does not contain plain text key
    with open(vault_file, "rb") as f:
        raw_bytes = f.read()
    assert b"sk-proj-test1234567890abcdef" not in raw_bytes


def test_list_keys_status(tmp_path):
    vault_file = tmp_path / "test_vault_status.enc"
    bridge = WindowsKeyringBridge(vault_path=vault_file)
    bridge.set_secret("GEMINI_API_KEY", "AIzaTestKey1234567890123456789012345")

    status = bridge.list_keys()
    assert status["GEMINI_API_KEY"] is True
    assert status["ANTHROPIC_API_KEY"] is False
