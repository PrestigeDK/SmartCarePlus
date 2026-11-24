"""
WiFi modul til SmartCare+ armbånd.
Håndterer forbindelsen til det trådløse netværk på ESP32.
"""

import time

import network


def connect_wifi(ssid: str, password: str, timeout_sec: int = 15) -> None:
    """
    Forbinder til WiFi og venter, til forbindelsen er oprettet.
    Gør ingenting, hvis der allerede er forbindelse.

    Args:
        ssid (str): Navnet på WiFi-netværket.
        password (str): Adgangskoden til WiFi-netværket.
        timeout_sec (int): Antal sekunder der maksimalt ventes på forbindelse.

    Raises:
        OSError: Hvis der ikke er forbindelse inden for timeout_sec.
    """
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        return

    wlan.connect(ssid, password)
    for _ in range(timeout_sec):
        if wlan.isconnected():
            return
        time.sleep(1)

    raise OSError(f"Ingen WiFi-forbindelse til {ssid} efter {timeout_sec} sekunder")
