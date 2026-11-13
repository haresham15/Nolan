"""
Speech-to-Text (STT) Engine: Faster-Whisper Large-v3-Turbo & Deepgram Nova-3
Features technical vocabulary boosting for J.A.R.V.I.S. keywords.
"""
from typing import List, Optional

TECHNICAL_VOCABULARY_BOOST = [
    "J.A.R.V.I.S.",
    "agy",
    "Antigravity",
    "Argon",
    "GlazeWM",
    "FastAPI",
    "pgvector",
    "LangGraph",
    "Tauri",
    "Next.js",
    "Zustand",
    "Tailwind",
    "Home Assistant",
    "Matter",
    "WLED",
    "Canvas LMS",
    "DaVinci Resolve",
]


class SpeechToTextEngine:
    def __init__(self, model_size: str = "large-v3-turbo", use_gpu: bool = True):
        self.model_size = model_size
        self.use_gpu = use_gpu
        self.vocab_prompt = ", ".join(TECHNICAL_VOCABULARY_BOOST)

    async def transcribe(self, audio_bytes: bytes, language: str = "en") -> str:
        """
        Transcribes raw audio bytes into text with technical vocabulary injection.
        """
        # In runtime with faster-whisper / CUDA installed:
        # segments, _ = self.model.transcribe(audio, initial_prompt=self.vocab_prompt)
        return "Simulated transcription with technical vocabulary boost."

    def post_process_transcript(self, raw_text: str) -> str:
        """
        Normalizes transcribed acronyms and technical names.
        """
        replacements = {
            "a g y": "agy",
            "a.g.y.": "agy",
            "glaze wm": "GlazeWM",
            "fast api": "FastAPI",
            "pg vector": "pgvector",
            "lang graph": "LangGraph",
            "next js": "Next.js",
        }
        processed = raw_text
        for old, new in replacements.items():
            processed = processed.replace(old, new)
        return processed
