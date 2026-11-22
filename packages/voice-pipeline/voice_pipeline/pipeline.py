"""
Unified N.O.L.A.N. Multi-Modal Audio Pipeline
Connects Wake-Word, VAD Barge-In, STT, and TTS into an end-to-end event stream.
"""
from typing import Optional, Callable
from .wakeword import WakeWordDetector
from .vad import SileroBargeInDetector
from .stt import SpeechToTextEngine
from .tts import TextToSpeechEngine


class AudioPipeline:
    def __init__(self):
        self.wake_detector = WakeWordDetector()
        self.barge_in_detector = SileroBargeInDetector()
        self.stt = SpeechToTextEngine()
        self.tts = TextToSpeechEngine()
        self.is_active = False

    def on_audio_frame(self, frame_bytes: bytes, jarvis_speaking: bool = False, nolan_speaking: bool = False) -> dict:
        """
        Process single audio frame:
        1. Check barge-in if Nolan is speaking
        2. Check wake-word if Nolan is idle
        """
        is_speaking = jarvis_speaking or nolan_speaking
        if is_speaking:
            interrupted = self.barge_in_detector.process_chunk(frame_bytes, jarvis_is_speaking=True)
            if interrupted:
                return {"event": "BARGE_IN_INTERRUPT"}
            return {"event": "SPEAKING_CONTINUES"}

        wake_detected = self.wake_detector.process_audio_frame(frame_bytes)
        if wake_detected:
            return {"event": "WAKE_WORD_TRIGGERED", "keyword": "hey_nolan"}

        return {"event": "IDLE"}


audio_pipeline = AudioPipeline()
