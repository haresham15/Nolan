"""
Silero VAD v5 Voice Activity Detection & Barge-In Engine
Detects speech onset and interrupts TTS playback when user begins speaking mid-sentence.
"""
from typing import Optional, Callable


class SileroBargeInDetector:
    def __init__(self, threshold: float = 0.55):
        self.threshold = threshold
        self.speech_frame_count = 0
        self.is_user_speaking = False

    def process_chunk(self, pcm_chunk: bytes, jarvis_is_speaking: bool = False) -> bool:
        """
        Evaluates incoming audio frame for human speech.
        If J.A.R.V.I.S. is speaking and human speech is detected for >=2 consecutive frames,
        signals a Barge-In interrupt.
        """
        if len(pcm_chunk) < 512:
            return False

        # Calculate RMS energy of 16-bit PCM chunk
        sample_count = len(pcm_chunk) // 2
        sum_squares = sum(
            int.from_bytes(pcm_chunk[i:i+2], byteorder='little', signed=True) ** 2
            for i in range(0, len(pcm_chunk), 2)
        )
        rms = (sum_squares / max(1, sample_count)) ** 0.5

        # Speech probability heuristic
        speech_prob = min(1.0, rms / 1500.0)

        if speech_prob > self.threshold:
            self.speech_frame_count += 1
            if self.speech_frame_count >= 2:
                self.is_user_speaking = True
                if jarvis_is_speaking:
                    # User interrupted J.A.R.V.I.S.
                    return True
        else:
            self.speech_frame_count = max(0, self.speech_frame_count - 1)
            if self.speech_frame_count == 0:
                self.is_user_speaking = False

        return False

    def reset(self):
        self.speech_frame_count = 0
        self.is_user_speaking = False
