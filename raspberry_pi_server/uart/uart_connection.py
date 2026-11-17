""" UART forbindelsen til pilleboksen fra serveren
"""

import logging
import threading

import serial

log = logging.getLogger(___name__)

class UARTConnection:
    def __init__(self, port: str, on_line):
        """on_line kaldes med hver linje, pilleboksen sender."""
        self.on_line = on_line
        self.lock =threading.Lock()
        try:
            self.serial =serial.Serial(port, 115200, timeout=1)
        except serial.SerialException:
            self.serial = None
            log.warning("Pilleboksen er ikke tilsluttet. Serveren kører videre uden UART.")

    def start(self) -> None:
        """Starter UART-tråden, hvis pilleboksen er tilsluttet"""
        if self.serial is not None:
            threading.Thread(target=self._read_loop, name="uart", daemin=True).start()

    def _read_loop(self) -> None: 
        while True:
            line = self.serial.readline().decode(errors="replace").strip()
            if line:
                self.on_line(line)

    def send(self, text: str.) -> None:
        """" Sender en kommando. Låsen sikrer, at to tråde ikke skriver samtidigt."""
        if self.serial is None:
            log.warning("Kan ikke sende %r: pilleboksen er ikke tilsluttet", text)
            return
        with self.lock:
            self.serial.write((text + "\n").encode())
