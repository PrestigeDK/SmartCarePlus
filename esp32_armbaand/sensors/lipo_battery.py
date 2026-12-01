"""
LiPo-batteri modul til SmartCare+ armbånd.
Håndterer aflæsning af batteriniveauet på et 3,7 V LiPo-batteri via ADC på ESP32.
"""

from machine import ADC, Pin


class LiPoBattery:
    """
    Klasse til at aflæse batteriniveauet i procent (0-100 %).
    """

    def __init__(
        self, pin_number: int = 35, adc_empty: int = 1815, adc_full: int = 2349
    ):
        """
        Initialiserer batterimålingen med den angivne GPIO-pin og opsætter ADC.

        Args:
            pin_number (int): GPIO-pinnummeret som spændingsdeleren er forbundet til.
            adc_empty (int): ADC-værdi når batteriet er tomt (0 %).
            adc_full (int): ADC-værdi når batteriet er fuldt opladet (100 %).

        Raises:
            RuntimeError: Hvis ADC ikke kan initialiseres på den angivne pin.
        """
        self.adc_empty = adc_empty
        self.adc_full = adc_full

        try:
            self.adc = ADC(Pin(pin_number))
            self.adc.atten(ADC.ATTN_11DB)
        except Exception as e:
            raise RuntimeError(
                f"Kunne ikke initialisere LiPoBattery på pin {pin_number}: {e}"
            ) from e

    def read_percentage(self) -> int:
        """
        Aflæser ADC og omregner værdien lineært til batteriprocent.

        Returns:
            int: Batteriniveauet i procent (0-100). Returnerer 0 ved fejl.
        """
        try:
            raw_value = self.adc.read()

            if raw_value <= self.adc_empty:
                return 0
            if raw_value >= self.adc_full:
                return 100

            fraction = (raw_value - self.adc_empty) / (self.adc_full - self.adc_empty)
            return int(fraction * 100)

        except Exception as e:
            print(f"Fejl under batterimåling: {e}")
            return 0
