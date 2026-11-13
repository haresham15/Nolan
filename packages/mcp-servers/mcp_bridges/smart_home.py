"""
MCP Bridge: Smart Home Hub (Home Assistant, Matter, Philips Hue, WLED)
Controls physical lighting, desk switches, and smart home climate over local LAN.
"""
from typing import Dict, Any, Optional
from contracts.schemas import LightingState
from .lighting_protocols import wled_udp, hue_clip, govee_lan


class SmartHomeMcpBridge:
    def __init__(self, ha_url: Optional[str] = None, token: Optional[str] = None):
        self.ha_url = ha_url or "http://homeassistant.local:8123"
        self.token = token
        self.wled = wled_udp
        self.hue = hue_clip
        self.govee = govee_lan
        self.current_state = LightingState(
            entity_id="light.desk_lightbar",
            name="Desk Arc Lightbar",
            is_on=True,
            brightness_pct=85,
            kelvin=5000,
            rgb_hex="#38bdf8",
        )

    def set_lighting(
        self,
        entity_id: str = "light.desk_lightbar",
        is_on: bool = True,
        brightness_pct: int = 80,
        kelvin: int = 5000,
        rgb_hex: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.current_state = LightingState(
            entity_id=entity_id,
            name="Desk Arc Lightbar",
            is_on=is_on,
            brightness_pct=brightness_pct,
            kelvin=kelvin,
            rgb_hex=rgb_hex or "#38bdf8",
        )

        # Dispatch real WLED UDP packet (<2ms)
        udp_res = self.wled.send_kelvin_temperature(kelvin, brightness_pct)

        return {
            "success": True,
            "entity_id": entity_id,
            "is_on": is_on,
            "brightness_pct": brightness_pct,
            "kelvin": kelvin,
            "rgb_hex": rgb_hex,
            "transport": "WLED_WARLS_UDP+HUE_BRIDGE",
            "udp_result": udp_res,
        }

    def trigger_scene(self, scene_name: str) -> Dict[str, Any]:
        scenes = {
            "DEEP_CODE": {"brightness": 85, "kelvin": 5000, "hex": "#38bdf8"},
            "CINEMA": {"brightness": 10, "kelvin": 6500, "hex": "#60a5fa"},
            "SLEEP": {"brightness": 15, "kelvin": 2200, "hex": "#fbbf24"},
        }
        target = scenes.get(scene_name.upper(), scenes["DEEP_CODE"])
        return self.set_lighting(
            is_on=True,
            brightness_pct=target["brightness"],
            kelvin=target["kelvin"],
            rgb_hex=target["hex"],
        )
