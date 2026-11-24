"""
MQTT modul til SmartCare+ serveren.
Modtager målinger fra armbåndene og sender påmindelser over TLS.

Mosquitto er selve brokeren og kører som sin egen tjeneste.

Protokol:
    smartcare/{device_id}/measurement  <-  "ID:1;HR:72;TEMP:33.4;BAT:87"
    smartcare/{device_id}/reminder     ->  "VIBRATE"
"""

import logging
import os
import threading
from collections.abc import Callable

import paho.mqtt.client as mqtt

MEASUREMENT_TOPIC = "smartcare/+/measurement"
REMINDER_TOPIC = "smartcare/{device_id}/reminder"
REMINDER_MESSAGE = "VIBRATE"

log = logging.getLogger(__name__)


class MQTTConnection:
    """
    Klasse til serverens forbindelse til MQTT-brokeren.
    """

    def __init__(self, on_message: Callable[[str], None]):
        """
        Opsætter klienten med login og TLS fra miljøvariablerne.

        Args:
            on_message (Callable[[str], None]): Kaldes med beskedens tekst,
                hver gang en måling modtages.
        """
        self.on_message = on_message
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.username_pw_set(
            os.environ["MQTT_USER"], os.environ["MQTT_PASSWORD"]
        )
        self.client.tls_set(ca_certs=os.environ["MQTT_CA"])
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_mqtt_message

    def start(self) -> None:
        """
        Starter forbindelsen i en baggrundstråd.
        Paho genopretter selv forbindelsen, også hvis brokeren ikke kører endnu.
        """
        self.client.connect_async(os.environ["MQTT_HOST"], int(os.environ["MQTT_PORT"]))
        threading.Thread(
            target=self.client.loop_forever,
            kwargs={"retry_first_connection": True},
            name="mqtt",
            daemon=True,
        ).start()

    def send_reminder(self, device_id: int) -> None:
        """
        Får armbåndet til at vibrere.

        Args:
            device_id (int): Armbåndets device_id.
        """
        topic = REMINDER_TOPIC.format(device_id=device_id)
        self.client.publish(topic, REMINDER_MESSAGE, qos=1)

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        """
        Abonnerer igen, hver gang forbindelsen genoprettes.
        """
        if reason_code.is_failure:
            log.warning("MQTT-brokeren afviste forbindelsen: %s", reason_code)
            return
        client.subscribe(MEASUREMENT_TOPIC, qos=1)
        log.info("Forbundet til MQTT-broker")

    def _on_mqtt_message(self, client, userdata, message) -> None:
        """
        Sender beskedens tekst videre til on_message.
        """
        self.on_message(message.payload.decode(errors="replace"))
