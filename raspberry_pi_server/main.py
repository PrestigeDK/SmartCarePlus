"""SmartCare+ server på Raspberry Pi. Startes af systemd.

Tråde:
  mqtt         modtager målinger fra armbåndene 
  uart         modtager linjer fra pilleboksen     
  worker       tager beskeder ud af køen, validerer og gemmer
  scheduler    udleverer forfaldne doser og sender påmindelser
  hovedtråden  Flask: REST API og dashboard

"""

import logging
import os
import queue
import threading
import time

import psycopg

from api.routes import create_app
from db import repository
from mqtt.mqtt_handler import MQTTHandler
from uart.uart_server import UARTServer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(threadName)s: %(message)s")
log = logging.getLogger("smartcare")

PILLEBOKS_ID = int(os.environ["PILLEBOKS_ID"])
CHECK_INTERVAL = 10  

message_queue = queue.Queue()
mqtt = MQTTHandler(lambda message: message_queue.put(("mqtt", message)))
uart = UARTServer(os.environ["UART_PORT"], lambda line: message_queue.put(("uart", line)))



def handle_message(source: str, message: str) -> None:
    """Validerer én besked med regex og gemmer den. Ugyldige beskeder afvises og logges."""
    if source == "mqtt":
        maaling = repository.valider_maaling(message)
        if maaling:
            repository.gem_maaling(maaling)
            return

    if source == "uart":
        uid = repository.valider_rfid(message)
        if uid:
            medarbejder_id = repository.find_medarbejder_ved_rfid(uid)
            repository.gem_rfid_scanning(PILLEBOKS_ID, uid, medarbejder_id)
            uart.send("ADGANG:OK" if medarbejder_id else "ADGANG:NEJ")
            return

        dosis_id = repository.valider_kvittering(message)
        if dosis_id is not None:
            log.info("Pilleboksen bekræfter udlevering af dosis %s", dosis_id)
            return

    log.warning("Afvist besked fra %s: %r", source, message)


def process_queue() -> None:
    """Tager beskeder ud af køen én ad gangen. En fejl stopper ikke tråden."""
    while True:
        source, message = message_queue.get()
        try:
            handle_message(source, message)
        except Exception:
            log.exception("Fejl ved behandling af %r", message)



def udlever(dosis_id: int, godkendt_af: int | None = None) -> bool:
    """Registrerer udleveringen i databasen FØR motoren drejer.

    Afviser databasen dosen (ukendt, for tidlig, allerede udleveret eller
    akut uden godkendelse), drejer motoren ikke (krav 8).
    """
    try:
        repository.registrer_udlevering(dosis_id, godkendt_af)
    except psycopg.Error as error:
        log.warning("Udlevering af dosis %s afvist: %s", dosis_id, error.diag.message_primary)
        return False
    uart.send(f"UDLEVER:{dosis_id}")
    return True


def send_paamindelse(borger_id: int) -> bool:
    """Finder borgerens armbånd og får det til at vibrere (krav 2)."""
    enhed_id = repository.hent_armbaand(borger_id)
    if enhed_id is None:
        return False
    mqtt.send_paamindelse(enhed_id)
    return True


def udlever_forfaldne_doser() -> None:
    """Tjekker medicinplanen hvert 10. sekund og udleverer forfaldne doser."""
    while True:
        try:
            for dosis in repository.hent_forfaldne_doser():
                if udlever(dosis["dosis_id"]):
                    send_paamindelse(dosis["borger_id"])
        except Exception:
            log.exception("Fejl i planlæggeren")
        time.sleep(CHECK_INTERVAL)


def main() -> None:
    mqtt.start()
    uart.start()
    threading.Thread(target=process_queue, name="worker", daemon=True).start()
    threading.Thread(target=udlever_forfaldne_doser, name="scheduler", daemon=True).start()

    app = create_app(udlever, send_paamindelse)
    cert, key = os.environ.get("TLS_CERT"), os.environ.get("TLS_KEY")
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("API_PORT", 443)),
        ssl_context=(cert, key) if cert else None,  # HTTPS (krav 6)
    )


if __name__ == "__main__":
    main()