"""
Tests for GlazeWM & Screen Capture Integrations
"""
import sys
from pathlib import Path

daemon_dir = Path(__file__).resolve().parent.parent
root_dir = daemon_dir.parent.parent
sys.path.insert(0, str(daemon_dir))

from integrations import glazewm, screen_capture


def test_glazewm_tiling():
    res = glazewm.tile_deep_engineering_split()
    assert res["success"] is True
    assert res["layout"] == "65_35_HORIZONTAL_SPLIT"


def test_screen_capture_ocr():
    res = screen_capture.capture_active_window()
    assert res["success"] is True
    assert "image_b64" in res
    assert len(res["image_b64"]) > 0
    assert "ocr_text" in res
    assert len(res["ocr_text"]) > 0
