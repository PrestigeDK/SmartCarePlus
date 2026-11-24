"""
LCD modul til SmartCare+ pilleboks.
Håndterer Educaboardets indbyggede 20x4 LCD-display (HD44780) i 4-bit tilstand.

Kræver gpio_lcd.py og lcd_api.py (python_lcd af Dave Hylands) på ESP32'en.
"""

from gpio_lcd import GpioLcd
from machine import PWM, Pin

# LCD'ens indbyggede tegnsæt mangler æ, ø og å, så de defineres som egne tegn (5x8)
DANISH_CHARACTERS = {
    "æ": (0, bytearray([0x00, 0x00, 0x1A, 0x05, 0x0F, 0x14, 0x1F, 0x00])),
    "ø": (1, bytearray([0x00, 0x01, 0x0E, 0x15, 0x15, 0x0E, 0x10, 0x00])),
    "å": (2, bytearray([0x04, 0x00, 0x0E, 0x01, 0x0F, 0x11, 0x0F, 0x00])),
}


class LCDDisplay:
    """
    Klasse til at vise beskeder på pilleboksens LCD-display.
    """

    def __init__(
        self,
        rs_pin: int = 27,
        enable_pin: int = 25,
        data_pins: tuple = (33, 32, 21, 22),
        contrast_pin: int = 23,
        contrast_duty: int = 300,
        rows: int = 4,
        columns: int = 20,
    ):
        """
        Initialiserer displayet og kontrasten.

        Args:
            rs_pin (int): GPIO-pinnummeret til RS (register select).
            enable_pin (int): GPIO-pinnummeret til E (enable).
            data_pins (tuple): GPIO-pinnumrene til D4, D5, D6 og D7.
            contrast_pin (int): GPIO-pinnummeret der styrer kontrasten med PWM.
            contrast_duty (int): PWM duty cycle (0-1023). Justér værdien,
                hvis teksten er utydelig eller ikke kan ses.
            rows (int): Antal linjer på displayet.
            columns (int): Antal tegn pr. linje.

        Raises:
            RuntimeError: Hvis displayet ikke kan initialiseres.
        """
        self.rows = rows
        self.columns = columns

        try:
            self.contrast = PWM(Pin(contrast_pin), freq=1000, duty=contrast_duty)
            d4_pin, d5_pin, d6_pin, d7_pin = data_pins
            self.lcd = GpioLcd(
                rs_pin=Pin(rs_pin, Pin.OUT),
                enable_pin=Pin(enable_pin, Pin.OUT),
                d4_pin=Pin(d4_pin, Pin.OUT),
                d5_pin=Pin(d5_pin, Pin.OUT),
                d6_pin=Pin(d6_pin, Pin.OUT),
                d7_pin=Pin(d7_pin, Pin.OUT),
                num_lines=rows,
                num_columns=columns,
            )
            for location, charmap in DANISH_CHARACTERS.values():
                self.lcd.custom_char(location, charmap)
        except Exception as e:
            raise RuntimeError(f"Kunne ikke initialisere LCDDisplay: {e}") from e

    def show_message(self, *lines: str) -> None:
        """
        Rydder displayet og viser én tekst pr. linje.
        Tekster ud over displayets størrelse afkortes.

        Args:
            *lines (str): Teksterne der vises, fra øverste linje og ned.
        """
        self.lcd.clear()
        for row, text in enumerate(lines[: self.rows]):
            self.lcd.move_to(0, row)
            self.lcd.putstr(self._encode(text[: self.columns]))

    @staticmethod
    def _encode(text: str) -> str:
        """
        Erstatter æ, ø og å med displayets egne tegn.

        Args:
            text (str): Teksten der skal vises.

        Returns:
            str: Teksten klar til displayet.
        """
        for character, (location, _) in DANISH_CHARACTERS.items():
            text = text.replace(character, chr(location))
        return text
