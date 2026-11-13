"""
Tests for WLED UDP, Philips Hue CLIP v2, and Govee LAN Lighting Controllers
"""
import sys
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(root_dir / "packages" / "contracts" / "python"))
sys.path.insert(0, str(root_dir / "packages" / "mcp-servers"))

from mcp_bridges.lighting_protocols import wled_udp, hue_clip, govee_lan


def test_wled_udp_packet_building():
    res = wled_udp.send_solid_color(r=255, g=128, b=0, brightness=200)
    assert res["success"] is True
    assert res["protocol"] == "WLED_WARLS_UDP"
    assert res["port"] == 21324
    assert res["bytes_sent"] > 60


def test_wled_kelvin_conversion():
    # Warm amber (2200K)
    res_warm = wled_udp.send_kelvin_temperature(2200, brightness_pct=50)
    assert res_warm["success"] is True

    # Cool daylight (5000K)
    res_cool = wled_udp.send_kelvin_temperature(5000, brightness_pct=85)
    assert res_cool["success"] is True


def test_hue_clip_v2_payload():
    res = hue_clip.set_light_state("light_strip_01", is_on=True, brightness=90, mirek=200)
    assert res["success"] is True
    assert res["protocol"] == "HUE_CLIP_V2"
    assert res["dimming"]["brightness"] == 90


def test_govee_lan_rgb():
    res = govee_lan.set_color_rgb(r=56, g=189, b=248)
    assert res["success"] is True
    assert res["protocol"] == "GOVEE_LAN_UDP"
    assert res["payload"]["msg"]["cmd"] == "colorwc"
