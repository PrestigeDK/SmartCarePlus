""" MQTT modtager målinger fra armbåndet og sender påmindelser. Mosquitto er brokeren og kører som sin egen tjeneste"""

import logging
import os
import threading

import paho.mqtt.client as mqtt

log = logging.getLogger(__name__)


class MQTTConnection:
    def __init__(self, on_message):
        """on_message kaldes med beskedens tekst, hver gang en måling modtages."""
        self.on_message = on_message
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.username_pw_set(os.environ["MQTT_USER"], os.environ["MQTT_PASSWORD"])
        self.client.tls_set(ca_certs=os.environ["MQTT_CA"])  #krypteret forbindelse
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_mqtt_message

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        # Abonnerer igen hver gang forbindelsen genoprettes
        client.subscribe("smartcare/+/maaling", qos=1)
        log.info("Forbundet til MQTT-broker")

    def _on_mqtt_message(self, client, userdata, message):
        self.on_message(message.payload.decode(errors="replace"))

    def start(self) -> None:
        """Forbinder og starter MQTT-tråden."""
        self.client.connect(os.environ["MQTT_HOST"], int(os.environ["MQTT_PORT"]))
        threading.Thread(target=self.client.loop_forever, name="mqtt", daemon=True).start()

    def send_paamindelse(self, enhed_id: int) -> None:
        """Får armbåndet til at vibrere (krav 2)."""
        self.client.publish(f"smartcare/{enhed_id}/paamindelse", "VIBRER", qos=1)