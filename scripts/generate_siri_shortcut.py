#!/usr/bin/env python3
"""
Apple iOS Siri Shortcut & Webhook Generator for Project N.O.L.A.N.
Generates an iOS Shortcut import schema and HMAC-authenticated test payloads.
"""
import argparse
import hmac
import hashlib
import json
import time
from pathlib import Path
from typing import Dict, Any


def generate_shortcut_schema(host: str = "127.0.0.1", port: int = 8420, secret: str = "NOLAN_SIRI_SECRET_2026") -> Dict[str, Any]:
    return {
        "shortcut_name": "Ask Nolan",
        "description": "Voice-triggered desktop AI orchestration and smart-home command bridge for N.O.L.A.N.",
        "invocation_phrase": "Hey Siri, Ask Nolan",
        "version": "2.0.0",
        "target_endpoint": f"http://{host}:{port}/api/v1/siri/webhook",
        "auth_type": "HMAC-SHA256",
        "workflow_steps": [
            {
                "step": 1,
                "action": "DictateText",
                "parameters": {"prompt": "What would you like Nolan to do, Nunu?", "language": "en-US"},
                "output_variable": "voice_transcript"
            },
            {
                "step": 2,
                "action": "GetBatteryLevel",
                "output_variable": "battery_level"
            },
            {
                "step": 3,
                "action": "GetCurrentFocusMode",
                "output_variable": "ios_focus_mode"
            },
            {
                "step": 4,
                "action": "GenerateHmacSignature",
                "algorithm": "SHA256",
                "secret_token": secret,
                "payload_source": "request_body"
            },
            {
                "step": 5,
                "action": "GetContentsOfURL",
                "method": "POST",
                "url": f"http://{host}:{port}/api/v1/siri/webhook",
                "headers": {
                    "Content-Type": "application/json",
                    "X-Siri-Signature": "[HMAC_SIGNATURE_HEX]"
                },
                "body_json": {
                    "voice_transcript": "[voice_transcript]",
                    "ios_focus_mode": "[ios_focus_mode]",
                    "battery_level": "[battery_level]",
                    "timestamp": "[CurrentDate.ISO8601]"
                }
            },
            {
                "step": 6,
                "action": "SpeakText",
                "parameters": {
                    "text": "[Response.response.voice_response.content]",
                    "rate": 0.52,
                    "pitch": 0.95
                }
            }
        ]
    }


def create_sample_signed_payload(secret: str, transcript: str, focus: str = "Work", battery: float = 0.85) -> tuple[Dict[str, Any], str, str]:
    payload = {
        "voice_transcript": transcript,
        "ios_focus_mode": focus,
        "battery_level": battery,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    payload_bytes = json.dumps(payload, separators=(',', ':')).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    
    curl_cmd = (
        f'curl -X POST "http://127.0.0.1:8420/api/v1/siri/webhook" '
        f'-H "Content-Type: application/json" '
        f'-H "X-Siri-Signature: {signature}" '
        f"-d '{json.dumps(payload)}'"
    )
    return payload, signature, curl_cmd


def main():
    parser = argparse.ArgumentParser(description="Generate iOS Siri Shortcut configuration for J.A.R.V.I.S.")
    parser.add_argument("--host", default="127.0.0.1", help="J.A.R.V.I.S. daemon host / Tailscale IP")
    parser.add_argument("--port", type=int, default=8420, help="Daemon port")
    parser.add_argument("--secret", default="JARVIS_SIRI_SECRET_2026", help="Shared HMAC secret")
    args = parser.parse_args()

    out_dir = Path(__file__).parent.parent / "docs" / "siri_shortcuts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "ask_nolan_shortcut.json"

    schema = generate_shortcut_schema(args.host, args.port, args.secret)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2)

    # Legacy alias
    legacy_file = out_dir / "ask_jarvis_shortcut.json"
    with open(legacy_file, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2)

    _, sig, curl_snippet = create_sample_signed_payload(args.secret, "I am heading back to my desk in 5 minutes.")

    print(f"[+] iOS Siri Shortcut definition written to: {out_file}")
    print(f"[+] Sample HMAC-SHA256 Signature: {sig}")
    print(f"\n[+] Ready-to-test curl command:\n{curl_snippet}\n")


if __name__ == "__main__":
    main()
