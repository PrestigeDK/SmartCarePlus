"""
UART modul til SmartCare+ serveren.
Håndterer forbindelsen fra Raspberry Pi til pilleboksen. Én besked pr. linje.

Protokol:
    Pi -> pilleboks:  "DISPENSE:12", "DISPENSE:12:URGENT" (nød-rum),
                      "ACCESS:OK", "ACCESS:DENIED"
    pilleboks -> Pi:  "DISPENSED:12", "ERROR:12", "RFID:A1 B2 C3 D4"
"""

import logging
import threading
import time
from collections.abc import Callable

import serial

BAUDRATE = 115200
RETRY_DELAY_SEC = 5

log = logging.getLogger(__name__)


class UARTConnection:
    """
    Klasse til linjebaseret UART-kommunikation med pilleboksen.
    """

    def __init__(self, port: str, on_line: Callable[[str], None]):
        """
        Åbner den serielle port. Serveren kører videre, selvom pilleboksen mangler.

        Args:
            port (str): Den serielle port, fx "/dev/serial0" (GPIO14/15).
            on_line (Callable[[str], None]): Kaldes med hver linje, pilleboksen sender.
        """
        self.on_line = on_line
        self.lock = threading.Lock()

        try:
            self.serial = serial.Serial(port, BAUDRATE, timeout=1)
        except serial.SerialException:
            self.serial = None
            log.warning(
                "Pilleboksen er ikke tilsluttet. Serveren kører videre uden UART."
            )

    def start(self) -> None:
        """
        Starter læsningen i en baggrundstråd, hvis porten er åben.
        """
        if self.serial is not None:
            threading.Thread(target=self._read_loop, name="uart", daemon=True).start()

    def send(self, text: str) -> None:
        """
        Sender én besked til pilleboksen.
        Låsen sikrer, at to tråde ikke skriver samtidigt.

        Args:
            text (str): Beskeden uden linjeskift.
        """
        if self.serial is None:
            log.warning("Kan ikke sende %r: pilleboksen er ikke tilsluttet", text)
            return

        with self.lock:
            try:
                self.serial.write((text + "\n").encode())
            except serial.SerialException as error:
                log.warning("Kunne ikke sende %r til pilleboksen: %s", text, error)

    def _read_loop(self) -> None:
        """
        Læser linjer fra pilleboksen. Mistes forbindelsen, forsøges den genåbnet.
        """
        while True:
            try:
                line = self.serial.readline().decode(errors="replace").strip()
            except serial.SerialException as error:
                # Én linje i loggen er nok. En traceback siger intet nyt her
                log.warning("Forbindelsen til pilleboksen er tabt: %s", error)
                self._reopen()
                continue

            if line:
                self.on_line(line)

    def _reopen(self) -> None:
        """
        Lukker porten og prøver at åbne den igen, indtil det lykkes.
        """
        while True:
            time.sleep(RETRY_DELAY_SEC)
            try:
                self.serial.close()
                self.serial.open()
                log.info("Forbindelsen til pilleboksen er genoprettet")
                return
            except serial.SerialException:
                pass  # Prøv igen efter næste pause uden at fylde loggen
