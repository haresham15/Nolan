"""
Tests for 8 Proactive J.A.R.V.I.S. Macro Protocols
"""
import sys
from pathlib import Path
import pytest

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))

import asyncio
from protocols.protocol_engine import ProtocolEngine
from contracts.schemas import ProtocolId


def test_morning_boot_briefing():
    engine = ProtocolEngine()
    res = asyncio.run(engine.execute_protocol(ProtocolId.MORNING_BOOT))
    assert res["status"] == "COMPLETED"
    assert "Columbus weather" in str(res["actions"])
    assert "Good morning, sir" in res["speech_summary"]


def test_deep_engineering_sprint():
    engine = ProtocolEngine()
    res = asyncio.run(engine.execute_protocol(ProtocolId.DEEP_SPRINT, {"project": "CustomJarvisConnector"}))
    assert res["status"] == "COMPLETED"
    assert any("GlazeWM" in act for act in res["actions"])
    assert "Deep Engineering Sprint initiated" in res["speech_summary"]


def test_academic_attack_protocol():
    engine = ProtocolEngine()
    res = asyncio.run(engine.execute_protocol(ProtocolId.ACADEMIC_ATTACK, {"course": "CSE 3461"}))
    assert res["status"] == "COMPLETED"
    assert any("Canvas LMS" in act for act in res["actions"])
