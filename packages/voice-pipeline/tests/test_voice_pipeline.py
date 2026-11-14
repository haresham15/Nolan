"""
Tests for Audio Pipeline, Wake-Word, VAD Barge-In, and STT
"""
import sys
from pathlib import Path

pkg_dir = Path(__file__).resolve().parent.parent
root_dir = pkg_dir.parent.parent
sys.path.insert(0, str(pkg_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from voice_pipeline import (
    WakeWordDetector,
    SileroBargeInDetector,
    SpeechToTextEngine,
    AudioPipeline,
)


def test_wake_word_silence():
    detector = WakeWordDetector()
    silence = b"\x00" * 2048
    assert detector.process_audio_frame(silence) is False


def test_vad_barge_in_detection():
    detector = SileroBargeInDetector(threshold=0.3)
    # Generate high energy simulated speech frame
    speech_frame = b"\x7f\x50" * 512

    # When J.A.R.V.I.S. is speaking and user speaks for 2 frames
    assert detector.process_chunk(speech_frame, jarvis_is_speaking=True) is False
    # Second consecutive frame triggers barge-in
    assert detector.process_chunk(speech_frame, jarvis_is_speaking=True) is True


def test_stt_post_processing():
    stt = SpeechToTextEngine()
    raw = "Deploy using a g y with fast api and glaze wm"
    cleaned = stt.post_process_transcript(raw)
    assert "agy" in cleaned
    assert "FastAPI" in cleaned
    assert "GlazeWM" in cleaned


def test_unified_audio_pipeline_barge_in():
    pipeline = AudioPipeline()
    speech_frame = b"\x7f\x50" * 512
    # First frame
    pipeline.on_audio_frame(speech_frame, jarvis_speaking=True)
    # Second frame triggers interrupt
    event = pipeline.on_audio_frame(speech_frame, jarvis_speaking=True)
    assert event["event"] == "BARGE_IN_INTERRUPT"
