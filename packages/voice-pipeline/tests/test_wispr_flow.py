"""
Unit tests for Wispr Flow Voice Integration & Speech Auto-Editing Engine.
"""
import sys
from pathlib import Path
import asyncio

pkg_dir = Path(__file__).resolve().parent.parent
root_dir = pkg_dir.parent.parent
sys.path.insert(0, str(pkg_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

from contracts.schemas import VoiceEngineType, WisprFlowContext, WisprFlowFormatMode
from voice_pipeline.wispr_flow import WisprFlowEngine, wispr_flow_engine
from voice_pipeline.stt import SpeechToTextEngine


def test_wispr_flow_filler_removal():
    engine = WisprFlowEngine()
    raw = "Um, Jarvis, can you uh, like, run the test suite you know right now"
    cleaned = engine.auto_edit_speech(raw)
    assert "um" not in cleaned.lower()
    assert "uh" not in cleaned.lower()
    assert "run the test suite" in cleaned.lower()


def test_wispr_flow_self_correction():
    engine = WisprFlowEngine()
    
    # 1. Self correction with 'actually make it'
    raw1 = "Set desk lightbar brightness to 30, wait no make it 85 percent"
    cleaned1 = engine.auto_edit_speech(raw1)
    assert "85 percent" in cleaned1
    assert "30" not in cleaned1

    # 2. Self correction with 'scratch that'
    raw2 = "Refactor the legacy script, scratch that, run the Playwright browser check"
    cleaned2 = engine.auto_edit_speech(raw2)
    assert "run the playwright browser check" in cleaned2.lower()
    assert "legacy script" not in cleaned2.lower()


def test_wispr_flow_technical_vocabulary():
    engine = WisprFlowEngine()
    raw = "Deploy a g y with ok l c h color tokens and next js on fast api"
    cleaned = engine.auto_edit_speech(raw)
    assert "agy" in cleaned
    assert "OKLCH" in cleaned
    assert "Next.js" in cleaned
    assert "FastAPI" in cleaned


def test_wispr_flow_code_command_format():
    engine = WisprFlowEngine()
    ctx = WisprFlowContext(
        active_app="Code.exe",
        window_title="CustomJarvisConnector - Visual Studio Code",
        format_mode=WisprFlowFormatMode.CODE_COMMAND
    )
    raw = "Create a function called camel case calculate user score in TypeScript"
    cleaned = engine.auto_edit_speech(raw, context=ctx)
    assert "`calculateUserScore`" in cleaned


def test_stt_engine_provider_switching():
    stt = SpeechToTextEngine(default_engine=VoiceEngineType.WISPR_FLOW)
    assert stt.active_engine == VoiceEngineType.WISPR_FLOW

    # Transcribe via Wispr Flow
    res_wispr = asyncio.run(stt.transcribe(b""))
    assert res_wispr["success"] is True
    assert "WISPR_FLOW" in res_wispr["provider"]

    # Switch to Faster-Whisper
    stt.set_engine(VoiceEngineType.FASTER_WHISPER)
    assert stt.active_engine == VoiceEngineType.FASTER_WHISPER

    res_whisper = asyncio.run(stt.transcribe(b""))
    assert res_whisper["success"] is True
    assert "FASTER_WHISPER" in res_whisper["provider"]
