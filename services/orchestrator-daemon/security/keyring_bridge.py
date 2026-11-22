"""
Windows 11 Credential Manager & DPAPI Vault Bridge
Provides encrypted local storage for API keys and tokens using native Windows DPAPI.
"""
import os
import sys
import json
import base64
from pathlib import Path
from typing import Dict, Any, Optional

VAULT_FILE = Path(__file__).parent.parent / ".jarvis_credentials_vault.enc"

# Check if running on Windows with ctypes available
IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_byte)),
        ]

    CryptProtectData = ctypes.windll.crypt32.CryptProtectData
    CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPCWSTR,
        ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    CryptProtectData.restype = wintypes.BOOL

    CryptUnprotectData = ctypes.windll.crypt32.CryptUnprotectData
    CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    CryptUnprotectData.restype = wintypes.BOOL


class WindowsKeyringBridge:
    """
    Encrypts and decrypts secrets using Windows Data Protection API (DPAPI).
    Stores credentials for:
    - Google Gemini / Vertex AI
    - Anthropic Claude API
    - OpenAI ChatGPT API
    - Home Assistant Long-Lived Access Token
    - ElevenLabs API Key
    - Canvas LMS Token
    """
    def __init__(self, vault_path: Path = VAULT_FILE):
        self.vault_path = vault_path
        self._memory_cache: Dict[str, str] = {}
        self._load_vault()

    def _dpapi_protect(self, data_bytes: bytes) -> bytes:
        if not IS_WINDOWS:
            return base64.b64encode(data_bytes)

        data_in = DATA_BLOB()
        data_in.cbData = len(data_bytes)
        data_in.pbData = ctypes.cast(ctypes.create_string_buffer(data_bytes), ctypes.POINTER(ctypes.c_byte))

        data_out = DATA_BLOB()
        if not CryptProtectData(ctypes.byref(data_in), "JARVIS_CREDENTIALS", None, None, None, 0, ctypes.byref(data_out)):
            raise RuntimeError("DPAPI encryption failed.")

        out_bytes = ctypes.string_at(data_out.pbData, data_out.cbData)
        ctypes.windll.kernel32.LocalFree(data_out.pbData)
        return out_bytes

    def _dpapi_unprotect(self, enc_bytes: bytes) -> bytes:
        if not IS_WINDOWS:
            return base64.b64decode(enc_bytes)

        data_in = DATA_BLOB()
        data_in.cbData = len(enc_bytes)
        data_in.pbData = ctypes.cast(ctypes.create_string_buffer(enc_bytes), ctypes.POINTER(ctypes.c_byte))

        data_out = DATA_BLOB()
        if not CryptUnprotectData(ctypes.byref(data_in), None, None, None, None, 0, ctypes.byref(data_out)):
            raise RuntimeError("DPAPI decryption failed.")

        out_bytes = ctypes.string_at(data_out.pbData, data_out.cbData)
        ctypes.windll.kernel32.LocalFree(data_out.pbData)
        return out_bytes

    def _load_vault(self):
        if not self.vault_path.exists():
            return
        try:
            with open(self.vault_path, "rb") as f:
                enc_data = f.read()
            dec_bytes = self._dpapi_unprotect(enc_data)
            self._memory_cache = json.loads(dec_bytes.decode("utf-8"))
        except Exception as e:
            # If decryption fails (e.g., initial corrupted vault), reset cache
            self._memory_cache = {}

    def _save_vault(self):
        json_data = json.dumps(self._memory_cache).encode("utf-8")
        enc_bytes = self._dpapi_protect(json_data)
        with open(self.vault_path, "wb") as f:
            f.write(enc_bytes)

    def set_secret(self, key_name: str, secret_value: str):
        """Sets a credential securely."""
        self._memory_cache[key_name] = secret_value
        self._save_vault()

    def get_secret(self, key_name: str, default: Optional[str] = None) -> Optional[str]:
        """Gets a credential (checks env variable first, then DPAPI vault)."""
        env_val = os.getenv(key_name)
        if env_val:
            return env_val
        return self._memory_cache.get(key_name, default)

    def list_keys(self) -> Dict[str, bool]:
        """Returns registered key names with masked status (never reveals secret values)."""
        standard_keys = [
            "GEMINI_API_KEY",
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "WISPR_FLOW_API_KEY",
            "ELEVENLABS_API_KEY",
            "HOME_ASSISTANT_TOKEN",
            "HOME_ASSISTANT_URL",
            "CANVAS_API_TOKEN",
            "CANVAS_BASE_URL",
            "SIRI_HMAC_SECRET",
            "TWILIO_ACCOUNT_SID",
            "TWILIO_AUTH_TOKEN",
            "TWILIO_FROM_NUMBER",
            "USER_PHONE_NUMBER",
            "JARVIS_PUBLIC_URL",
            "JARVIS_API_BEARER_TOKEN",
            "TELEGRAM_BOT_TOKEN",
            "TELEGRAM_CHAT_ID",
            "NTFY_TOPIC",
            "PUSHCUT_API_KEY",
            "GITHUB_WEBHOOK_SECRET",
        ]
        status = {}
        for k in standard_keys:
            val = self.get_secret(k)
            status[k] = bool(val and len(val) > 0)
        return status


keyring_bridge = WindowsKeyringBridge()
