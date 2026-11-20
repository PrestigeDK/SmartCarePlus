"""SmartCare+ serveren på Raspberry Pi. Startes af systemd.

Tråde: mqtt og uart lægger beskeder i én kø, worker gemmer dem, scheduler udleverer
medicin, og hovedtråden kører Flask. Køen er trådsikker, så ingen beskeder går tabt.
"""

import logging
import os
import queue
import threading
import time

import psycopg

from dashboard.app import create_app
from db import repository
from mqtt.mqtt_connection import MQTTConnection
from uart.uart_connection import UARTConnection

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(threadName)s: %(message)s")
log = logging.getLogger("smartcare")

PILLBOX_ID = int(os.environ["PILLBOX_ID"])
CHECK_SECONDS = 10

messages = queue.Queue()
mqtt = MQTTConnection(lambda text: messages.put(("mqtt", text)))
uart = UARTConnection(os.environ["UART_PORT"], lambda text: messages.put(("uart", text)))


def handle_message(source: str, text: str) -> None:
    """Validerer én besked og gemmer den. Ugyldige beskeder afvises og logges."""
    if source == "mqtt":
        measurement = repository.validate_measurement(text)
        if measurement:
            repository.save_measurement(measurement)
            return

    if source == "uart":
        uid = repository.validate_rfid(text)
        if uid:
            employee_id = repository.find_employee_by_rfid(uid)
            repository.save_rfid_scan(PILLBOX_ID, uid, employee_id)
            uart.send("ADGANG:OK" if employee_id else "ADGANG:NEJ")
            return

        dose_id = repository.validate_receipt(text)
        if dose_id is not None:
            log.info("Pilleboksen har udleveret dosis %s", dose_id)
            return

    log.warning("Afvist besked fra %s: %r", source, text)


def process_messages() -> None:
    """Behandler én besked ad gangen. En fejl stopper ikke tråden."""
    while True:
        source, text = messages.get()
        try:
            handle_message(source, text)
        except Exception:
            log.exception("Fejl ved besked %r", text)


def dispense(dose_id: int, approved_by: int | None = None) -> bool:
    """Databasen tjekker reglerne først. Kun hvis den godkender, drejer pilleboksen."""
    try:
        repository.register_dispensing(dose_id, approved_by)
    except psycopg.Error as error:
        log.warning("Dosis %s afvist: %s", dose_id, error.diag.message_primary)
        return False
    uart.send(f"UDLEVER:{dose_id}")
    return True


def send_reminder(citizen_id: int) -> bool:
    device_id = repository.get_wristband(citizen_id)
    if device_id is None:
        return False
    mqtt.send_reminder(device_id)
    return True


def dispense_due_doses() -> None:
    """Udleverer doser, der er forfaldne, og får armbåndet til at vibrere."""
    while True:
        try:
            for dose in repository.get_due_doses():
                if dispense(dose["dose_id"]):
                    send_reminder(dose["citizen_id"])
        except Exception:
            log.exception("Fejl i planlæggeren")
        time.sleep(CHECK_SECONDS)


def main() -> None:
    mqtt.start()
    uart.start()
    threading.Thread(target=process_messages, name="worker", daemon=True).start()
    threading.Thread(target=dispense_due_doses, name="scheduler", daemon=True).start()

    app = create_app(dispense, send_reminder)
    app.run(host="0.0.0.0", port=443, ssl_context=(os.environ["TLS_CERT"], os.environ["TLS_KEY"]))


if __name__ == "__main__":
    main()