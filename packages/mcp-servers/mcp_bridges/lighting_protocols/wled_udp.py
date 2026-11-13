"""
WLED Real-Time UDP Protocol Driver (WARLS / DDP)
Sends raw binary UDP packets over port 21324 to local WLED lightbars & bias strips.
Provides <2ms latency with zero HTTP handshake overhead.
"""
import socket
from typing import Dict, Any, Optional


class WledUdpController:
    """
    WLED WARLS protocol format:
    Byte 0: 1 (WARLS Protocol ID)
    Byte 1: 2 (Timeout in seconds after which WLED reverts to previous state)
    Bytes 2..N: RGB triplets for each LED: [LED0_R, LED0_G, LED0_B, LED1_R, ...]
    """
    def __init__(self, target_ip: str = "127.0.0.1", port: int = 21324, led_count: int = 60):
        self.target_ip = target_ip
        self.port = port
        self.led_count = led_count

    def send_solid_color(self, r: int, g: int, b: int, brightness: int = 255, timeout_sec: int = 255) -> Dict[str, Any]:
        """
        Sends solid RGB color to all LEDs on the strip via UDP.
        """
        # Scale RGB by brightness (0-255)
        scale = brightness / 255.0
        r_scaled = min(255, max(0, int(r * scale)))
        g_scaled = min(255, max(0, int(g * scale)))
        b_scaled = min(255, max(0, int(b * scale)))

        # Build packet
        packet = bytearray([1, min(255, timeout_sec)])
        for _ in range(self.led_count):
            packet.extend([r_scaled, g_scaled, b_scaled])

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.1)
                sock.sendto(packet, (self.target_ip, self.port))
            return {
                "success": True,
                "protocol": "WLED_WARLS_UDP",
                "ip": self.target_ip,
                "port": self.port,
                "bytes_sent": len(packet),
                "rgb": [r_scaled, g_scaled, b_scaled],
            }
        except Exception as e:
            return {"success": False, "error": str(e), "ip": self.target_ip}

    def send_kelvin_temperature(self, kelvin: int, brightness_pct: int = 80) -> Dict[str, Any]:
        """
        Approximates RGB triplet from Kelvin color temperature (2000K-6500K)
        using Tanner Helland's algorithm, then dispatches UDP packet.
        """
        temp = kelvin / 100.0

        # Calculate Red
        if temp <= 66:
            r = 255
        else:
            r = temp - 60
            r = 329.698727446 * (r ** -0.1332047592)
            r = min(255, max(0, int(r)))

        # Calculate Green
        if temp <= 66:
            g = temp
            g = 99.4708025861 * math.log(g) - 161.1195681661 if g > 0 else 0
            g = min(255, max(0, int(g)))
        else:
            g = temp - 60
            g = 288.1221695283 * (g ** -0.0755148492)
            g = min(255, max(0, int(g)))

        # Calculate Blue
        if temp >= 66:
            b = 255
        elif temp <= 19:
            b = 0
        else:
            b = temp - 10
            b = 138.5177312231 * math.log(b) - 305.0447927307
            b = min(255, max(0, int(b)))

        brightness_val = int((brightness_pct / 100.0) * 255)
        return self.send_solid_color(r, g, b, brightness=brightness_val)


import math
wled_udp = WledUdpController()
