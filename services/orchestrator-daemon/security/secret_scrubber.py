"""
Pre-Flight Secret & PII Redaction Filter
Scans outgoing payloads before external API calls to prevent credential leakage.
"""
import re
from typing import Tuple

SECRET_PATTERNS = [
    # Database connection URL credentials (e.g. postgresql://user:password@host)
    (r":\/\/[a-zA-Z0-9_\-\.]+:(?:[^@\s\/]+)@", "://__JARVIS_USER__:__JARVIS_SECRET_REDACTED__@"),
    # AWS Access Keys
    (r"(?:AKIA|ABIA|ACCA|ASIA)[0-9A-Z]{16}", "__JARVIS_SECRET_REDACTED__"),
    # OpenAI API Keys
    (r"sk-[a-zA-Z0-9_-]{32,}", "__JARVIS_SECRET_REDACTED__"),
    # Anthropic API Keys
    (r"sk-ant-[a-zA-Z0-9_-]{32,}", "__JARVIS_SECRET_REDACTED__"),
    # Google AI / API Keys
    (r"AIza[0-9A-Za-z-_]{35}", "__JARVIS_SECRET_REDACTED__"),
    # GitHub Personal Access Tokens
    (r"gh[pousr]_[0-9a-zA-Z]{36,}", "__JARVIS_SECRET_REDACTED__"),
    # Generic Private Keys
    (r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", "__JARVIS_SECRET_REDACTED__"),
    # Bearer Tokens
    (r"Bearer\s+[a-zA-Z0-9_\-\.]{25,}", "Bearer __JARVIS_SECRET_REDACTED__"),
    # Generic Password assignment in .env or code
    (r"(?i)(password|secret|token|api_key)\s*[:=]\s*['\"][^'\"]{8,}['\"]", r"\1='__JARVIS_SECRET_REDACTED__'"),
]


class SecretScrubber:
    def __init__(self):
        self.compiled_rules = [(re.compile(pattern), repl) for pattern, repl in SECRET_PATTERNS]

    def scrub(self, content: str) -> Tuple[str, int]:
        """
        Replaces all detected secret patterns with __JARVIS_SECRET_REDACTED__.
        Returns the scrubbed string and the count of redactions made.
        """
        redactions = 0
        scrubbed = content
        for pattern, repl in self.compiled_rules:
            matches = len(pattern.findall(scrubbed))
            if matches > 0:
                redactions += matches
                scrubbed = pattern.sub(repl, scrubbed)
        return scrubbed, redactions


scrubber = SecretScrubber()
