"""
UART modul til SmartCare+ pilleboks.
Håndterer kommunikationen med Raspberry Pi. Én besked pr. linje.

Protokol:
    Pi -> pilleboks:  "DISPENSE:12", "DISPENSE:12:URGENT" (nød-rum),
                      "ACCESS:OK", "ACCESS:DENIED"
    pilleboks -> Pi:  "DISPENSED:12", "ERROR:12", "RFID:A1 B2 C3 D4"
"""

from machine import UART, Pin

MAX_LINE_LENGTH = 128


class UARTConnection:
    """
    Klasse til linjebaseret UART-kommunikation med Raspberry Pi.
    """

    def __init__(
        self,
        uart_id: int = 1,
        tx_pin: int = 1,
        rx_pin: int = 3,
        baudrate: int = 115200,
    ):
        """
        Initialiserer UART-forbindelsen.

        GPIO1/3 deles med USB-porten og REPL (UART0). Når UART1 tager pinnene,
        sendes print() ikke længere ud, og USB/REPL virker ikke, før ESP32'en
        genstartes. Derfor må USB-kablet ikke sidde i, mens Pi'en er tilsluttet.

        Args:
            uart_id (int): Nummeret på den UART der bruges. UART1 adskiller Pi'ens
                data fra REPL.
            tx_pin (int): GPIO-pinnummeret der sender til Pi'ens RX.
            rx_pin (int): GPIO-pinnummeret der modtager fra Pi'ens TX.
            baudrate (int): Hastigheden. Skal være den samme som på serveren.

        Raises:
            RuntimeError: Hvis UART ikke kan initialiseres.
        """
        self.buffer = b""

        try:
            self.uart = UART(uart_id, baudrate=baudrate, tx=Pin(tx_pin), rx=Pin(rx_pin))
        except Exception as e:
            raise RuntimeError(f"Kunne ikke initialisere UART {uart_id}: {e}") from e

    def send(self, text: str) -> None:
        """
        Sender én besked til Raspberry Pi.

        Args:
            text (str): Beskeden uden linjeskift.
        """
        self.uart.write((text + "\n").encode())

    def read_line(self) -> str | None:
        """
        Læser uden at blokere. Halve linjer gemmes, til resten er modtaget.

        Returns:
            str | None: En hel linje uden linjeskift, eller None hvis der ikke er
                modtaget en hel linje endnu.
        """
        if self.uart.any():
            data = self.uart.read()
            if data:
                self.buffer += data

        if b"\n" not in self.buffer:
            # Kasser støj, så bufferen ikke vokser, hvis linjeskiftet aldrig kommer
            if len(self.buffer) > MAX_LINE_LENGTH:
                self.buffer = b""
            return None

        line, self.buffer = self.buffer.split(b"\n", 1)
        try:
            return line.decode().strip()
        except UnicodeError:
            return None
