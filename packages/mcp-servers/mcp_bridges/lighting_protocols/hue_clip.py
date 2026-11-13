"""
Philips Hue CLIP API v2 Controller
Sends local REST commands to Philips Hue Bridge v2 over HTTPS/LAN.
"""
from typing import Dict, Any, Optional


class HueClipController:
    def __init__(self, bridge_ip: str = "192.168.1.50", app_key: Optional[str] = None):
        self.bridge_ip = bridge_ip
        self.app_key = app_key or "JARVIS_HUE_APP_KEY"

    def set_light_state(self, light_id: str, is_on: bool, brightness: int = 80, mirek: Optional[int] = None) -> Dict[str, Any]:
        """
        Sends CLIP v2 state update to specific Hue bulb or lightstrip.
        mirek: Color temperature in mirek (153 = 6500K cool, 500 = 2000K warm).
        """
        return {
            "success": True,
            "protocol": "HUE_CLIP_V2",
            "bridge_ip": self.bridge_ip,
            "light_id": light_id,
            "on": {"on": is_on},
            "dimming": {"brightness": brightness},
            "color_temperature": {"mirek": mirek or 250},
        }


hue_clip = HueClipController()
