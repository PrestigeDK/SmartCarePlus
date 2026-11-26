"""
Hovedprogram til SmartCare+ serveren på Raspberry Pi. Startes af systemd.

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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(threadName)s: %(message)s"
)
log = logging.getLogger("smartcare")

PILLBOX_ID = int(os.environ["PILLBOX_ID"])
CHECK_INTERVAL_SEC = 10

messages = queue.Queue()
mqtt_connection = MQTTConnection(lambda text: messages.put(("mqtt", text)))
uart_connection = UARTConnection(
    os.environ["UART_PORT"], lambda text: messages.put(("uart", text))
)


def handle_message(source: str, text: str) -> None:
    """
    Validerer én besked og behandler den. Ugyldige beskeder afvises og logges.

    Args:
        source (str): Hvor beskeden kom fra, "mqtt" eller "uart".
        text (str): Beskedens indhold.
    """
    if source == "mqtt":
        measurement = repository.validate_measurement(text)
        if measurement:
            repository.save_measurement(measurement)
            return

    if source == "uart":
        uid = repository.validate_rfid(text)
        if uid:
            handle_rfid_scan(uid)
            return

        dose_id = repository.validate_dispensed(text)
        if dose_id is not None:
            log.info("Pilleboksen har udleveret dosis %s", dose_id)
            return

        dose_id = repository.validate_dispense_error(text)
        if dose_id is not None:
            log.error("Pilleboksen kunne ikke udlevere dosis %s", dose_id)
            return

    log.warning("Afvist besked fra %s: %r", source, text)


def handle_rfid_scan(uid: str) -> None:
    """
    Godkender eller afviser en RFID-scanning. Er brikken godkendt, udleveres
    den ældste akutte dosis, der venter.

    Args:
        uid (str): Brikkens UID.
    """
    employee_id = repository.find_employee_by_rfid(uid)
    repository.save_rfid_scan(PILLBOX_ID, uid, employee_id)

    if employee_id is None:
        uart_connection.send("ACCESS:DENIED")
        return

    uart_connection.send("ACCESS:OK")
    dose_id = repository.get_pending_urgent_dose(PILLBOX_ID)
    if dose_id is not None:
        dispense(dose_id, approved_by=employee_id)


def process_messages() -> None:
    """
    Behandler én besked ad gangen fra køen. En fejl stopper ikke tråden.
    """
    while True:
        source, text = messages.get()
        try:
            handle_message(source, text)
        except Exception:
            log.exception("Fejl ved besked %r", text)


def dispense(dose_id: int, approved_by: int | None = None) -> bool:
    """
    Udleverer en dosis. Databasen tjekker reglerne først, og kun hvis den
    godkender, drejer pilleboksen.

    Args:
        dose_id (int): Dosen der udleveres.
        approved_by (int | None): Medarbejderen der godkender en akut dosis.

    Returns:
        bool: True hvis udleveringen blev godkendt og sendt til pilleboksen.
    """
    try:
        repository.register_dispensing(dose_id, approved_by)
    except psycopg.Error as error:
        log.warning("Dosis %s afvist: %s", dose_id, error.diag.message_primary)
        return False

    # Akutte doser ligger i nød-rummet, så pilleboksen skal vide hvilken slags det er
    if repository.is_urgent_dose(dose_id):
        log.info("Sender akut dosis %s til pilleboksens nød-rum", dose_id)
        uart_connection.send(f"DISPENSE:{dose_id}:URGENT")
    else:
        log.info("Sender dosis %s til pilleboksen", dose_id)
        uart_connection.send(f"DISPENSE:{dose_id}")
    return True


def send_reminder(citizen_id: int) -> bool:
    """
    Får borgerens armbånd til at vibrere.

    Args:
        citizen_id (int): Borgeren.

    Returns:
        bool: True hvis påmindelsen blev sendt. False hvis borgeren intet armbånd har.
    """
    device_id = repository.get_wristband(citizen_id)
    if device_id is None:
        log.warning("Borger %s har intet armbånd. Påmindelse ikke sendt", citizen_id)
        return False

    log.info("Sender påmindelse til armbånd %s", device_id)
    mqtt_connection.send_reminder(device_id)
    return True


def dispense_due_doses() -> None:
    """
    Udleverer forfaldne doser og får armbåndet til at vibrere. Tjekker hvert 10. sekund.
    """
    while True:
        try:
            for dose in repository.get_due_doses(PILLBOX_ID):
                if dispense(dose["dose_id"]):
                    send_reminder(dose["citizen_id"])
        except Exception:
            log.exception("Fejl i planlæggeren")
        time.sleep(CHECK_INTERVAL_SEC)


def main() -> None:
    """
    Starter forbindelserne og trådene og kører derefter Flask i hovedtråden.
    """
    mqtt_connection.start()
    uart_connection.start()
    threading.Thread(target=process_messages, name="worker", daemon=True).start()
    threading.Thread(target=dispense_due_doses, name="scheduler", daemon=True).start()

    app = create_app(dispense, send_reminder)
    app.run(
        host="0.0.0.0",
        port=443,
        ssl_context=(os.environ["TLS_CERT"], os.environ["TLS_KEY"]),
    )


if __name__ == "__main__":
    main()
