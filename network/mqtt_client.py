
import ssl
import time

import network
import ntptime
from umqtt.simple import MQTTClient


def connect_wifi(ssid: str, password: str) -> None:
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(ssid, password)
    while not wlan.isconnected():
        time.sleep(1)


def connect_mqtt(client_id, host, user, password, on_message) -> MQTTClient:
    """Forbinder til Mosquitto på port 8883 og kontrollerer serverens certifikat."""
    # TLS kræver korrekt ur, ellers kan certifikatets gyldighed ikke tjekkes
    ntptime.settime()

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.verify_mode = ssl.CERT_REQUIRED
    with open("ca.der", "rb") as f:
        ctx.load_verify_locations(cadata=f.read())

    client = MQTTClient(client_id, host, port=8883, user=user, password=password, ssl=ctx)
    client.set_callback(on_message)
    client.connect()
    return client

