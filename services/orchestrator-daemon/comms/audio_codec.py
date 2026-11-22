"""
Zero-Lag Telephony <-> Gemini Live Audio Codec Bridge
Converts between:
- Twilio Media Streams: 8kHz mono G.711 mu-law (base64 JSON frames)
- Gemini 3.8 Live API Input: 16kHz mono 16-bit little-endian PCM (audio/pcm;rate=16000)
- Gemini 3.8 Live API Output: 24kHz mono 16-bit little-endian PCM

Uses C-accelerated `audioop` / `audioop-lts` (<1ms per 20ms packet) with stateful ratecv
to avoid frame-boundary clicks, plus a pure-Python fallback if audioop is unavailable.
"""
import base64
import struct
from typing import Optional

try:
    import audioop  # Python <=3.12 stdlib or audioop-lts on Python 3.13+
except ImportError:
    audioop = None


# Pure-Python ITU-T G.711 mu-law fallback (only used if audioop-lts is missing)
_BIAS = 0x84
_CLIP = 32635


def _py_ulaw_byte_to_pcm16(u_val: int) -> int:
    u_val = (~u_val) & 0xFF
    sign = u_val & 0x80
    exponent = (u_val >> 4) & 0x07
    mantissa = u_val & 0x0F
    sample = ((mantissa << 3) + _BIAS) << exponent
    sample -= _BIAS
    return -sample if sign else sample


def _py_pcm16_to_ulaw_byte(sample: int) -> int:
    sign = 0x80 if sample < 0 else 0x00
    if sample < 0:
        sample = -sample
    if sample > _CLIP:
        sample = _CLIP
    sample += _BIAS
    exponent = 7
    mask = 0x4000
    while exponent > 0 and not (sample & mask):
        exponent -= 1
        mask >>= 1
    mantissa = (sample >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa)) & 0xFF


class TwilioGeminiAudioCodec:
    """Per-call stateful audio transcoder maintaining resampling filter state across frames."""

    def __init__(self):
        self._in_state = None
        self._out_state = None

    def reset(self):
        self._in_state = None
        self._out_state = None

    def twilio_ulaw_to_gemini_pcm16k(self, ulaw_bytes: bytes) -> bytes:
        """Converts 8kHz G.711 mu-law bytes -> 16kHz 16-bit LE mono PCM bytes."""
        if not ulaw_bytes:
            return b""
        if audioop is not None:
            pcm8k = audioop.ulaw2lin(ulaw_bytes, 2)
            pcm16k, self._in_state = audioop.ratecv(pcm8k, 2, 1, 8000, 16000, self._in_state)
            return pcm16k

        # Pure-Python linear 2x upsample fallback
        samples_8k = [_py_ulaw_byte_to_pcm16(b) for b in ulaw_bytes]
        out = []
        for i, s in enumerate(samples_8k):
            nxt = samples_8k[i + 1] if i + 1 < len(samples_8k) else s
            out.append(s)
            out.append((s + nxt) // 2)
        return struct.pack(f"<{len(out)}h", *out)

    def gemini_pcm24k_to_twilio_ulaw(self, pcm24k_bytes: bytes) -> bytes:
        """Converts 24kHz 16-bit LE mono PCM bytes -> 8kHz G.711 mu-law bytes."""
        if not pcm24k_bytes:
            return b""
        # Align to 2-byte sample boundary
        if len(pcm24k_bytes) % 2 == 1:
            pcm24k_bytes = pcm24k_bytes[:-1]
        if not pcm24k_bytes:
            return b""

        if audioop is not None:
            pcm8k, self._out_state = audioop.ratecv(pcm24k_bytes, 2, 1, 24000, 8000, self._out_state)
            return audioop.lin2ulaw(pcm8k, 2)

        # Pure-Python 3x decimation fallback
        count = len(pcm24k_bytes) // 2
        samples = struct.unpack(f"<{count}h", pcm24k_bytes)
        decimated = samples[::3]
        return bytes(_py_pcm16_to_ulaw_byte(s) for s in decimated)

    def decode_twilio_media_b64(self, payload_b64: str) -> bytes:
        return self.twilio_ulaw_to_gemini_pcm16k(base64.b64decode(payload_b64))

    def encode_gemini_pcm24k_b64(self, pcm24k_bytes: bytes) -> str:
        ulaw = self.gemini_pcm24k_to_twilio_ulaw(pcm24k_bytes)
        return base64.b64encode(ulaw).decode("ascii")
