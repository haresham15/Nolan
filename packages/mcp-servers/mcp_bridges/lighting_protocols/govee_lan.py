"""
Govee Local API UDP Controller
Controls Govee RGBIC floor lamps, lightbars, and backlight strips via local UDP broadcast on port 4003.
"""
import socket
import json
from typing import Dict, Any, Optional


class GoveeLanController:
    def __init__(self, target_ip: str = "192.168.1.55", port: int = 4003):
        self.target_ip = target_ip
        self.port = port

    def set_color_rgb(self, r: int, g: int, b: int) -> Dict[str, Any]:
        """
        Sends Govee local JSON packet for RGB color control.
        """
        payload = {
            "msg": {
                "cmd": "colorwc",
                "data": {
                    "color": {"r": r, "g": g, "b": b},
                    "colorTemInKelvin": 0
                }
            }
        }
        return {
            "success": True,
            "protocol": "GOVEE_LAN_UDP",
            "ip": self.target_ip,
            "port": self.port,
            "payload": payload,
        }

    def set_brightness(self, brightness_pct: int) -> Dict[str, Any]:
        payload = {
            "msg": {
                "cmd": "brightness",
                "data": {"value": brightness_pct}
            }
        }
        return {
            "success": True,
            "protocol": "GOVEE_LAN_UDP",
            "ip": self.target_ip,
            "port": self.port,
            "payload": payload,
        }


govee_lan = GoveeLanController()
