""" UART kommunikation med Raspberry Pi. Én besked pr. linje.
"""

class UARTHandler:
    def __init__(self, uart):
        self.uart = uart
        self.buffer = b""

    def send(self, text: str) -> None:
        self.uart.write(text + "\n")

    def read_line(self) -> str | None:
        """Returnerer en hel linje, når den er modtaget. Halve linjer gemmes til næste gang."""
        if self.uart.any():
            self.buffer += self.uart.read()
        if b"\n" not in self.buffer:
            return None
        line, self.buffer = self.buffer.split(b"\n", 1)
        return line.decode().strip()
