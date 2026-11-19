"""WiFi og MQTT over TLS til armbåndet.

Kræver umqtt.simple 1.4 eller nyere, som tager imod en SSLContext.
"""

import ssl
import time

import network
import ntptime
from umqtt.simple import MQTTClient


def connect_wifi(ssid: str, password: str, timeout: int = 15) -> None:
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        return
    wlan.connect(ssid, password)
    for _ in range(timeout):
        if wlan.isconnected():
            return
        time.sleep(1)
    raise OSError("Ingen WiFi-forbindelse")


def connect_mqtt(client_id: str, host: str, user: str, password: str, on_message) -> MQTTClient:
    """Forbinder på port 8883 og tjekker serverens certifikat med ca.der."""
    ntptime.settime()  # TLS skal kende klokken for at tjekke, om certifikatet er gyldigt

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.verify_mode = ssl.CERT_REQUIRED
    with open("ca.der", "rb") as f:
        ctx.load_verify_locations(cadata=f.read())

    client = MQTTClient(client_id, host, port=8883, user=user, password=password, ssl=ctx)
    client.set_callback(on_message)
    client.connect()
    return client