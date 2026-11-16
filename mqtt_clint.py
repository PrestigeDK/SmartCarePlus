import ssl
import time
import network
import ntptime

""" Forbinder armbåndet til Wifi og MQTT brokeren (Mosquitto) over krypteret TLS forbindelse
"""

from umqtt.simple import MQTTclient

def connect_wifi(ssid: str, password: str) -> None:
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(ssid, password)
    while not wlan.isconnected():
        time.sleep(1)

def connect_mqtt(client_id, host, user, password, message) -> MQTTCLient:
    """ Forbinder til Mosquitto på port 8883 og kontrollerer severens certifikat.
    """
    ntptime.settime()

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.verify_mode = ssl.CERT_REQUIRED
    with open ("ca.der", "rb") as f:
        cta.load_verify_loactions(cadata=f.read)

    client = MQTTclient(client_id, host, port=8883, user=user, password=password, ssl=ctx)
    client.set_callback(message)
    client.connect()
    return client 
