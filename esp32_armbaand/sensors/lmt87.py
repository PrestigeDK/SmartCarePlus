"""
LMT87 temperaturmodul til SmartCare+ armbånd.
Håndterer aflæsning af temperatur fra en analog LMT87-sensor via ADC på ESP32.
"""

from machine import ADC, Pin

# Approksimeret reference for LMT87: ca. 2231 mV ved 30 °C og ca. 13,6 mV fald pr. °C
REFERENCE_TEMPERATURE_C = 30.0
REFERENCE_VOLTAGE_MV = 2231.0
SLOPE_MV_PER_C = 13.6


class TemperatureSensor:
    """
    Klasse til at aflæse temperaturen i °C fra en LMT87-sensor.
    """

    def __init__(self, pin_number: int = 36, samples: int = 16):
        """
        Initialiserer sensoren med den angivne GPIO-pin og opsætter ADC.

        Args:
            pin_number (int): GPIO-pinnummeret som sensoren er forbundet til.
            samples (int): Antal aflæsninger der tages gennemsnit af pr. måling.

        Raises:
            RuntimeError: Hvis ADC ikke kan initialiseres på den angivne pin.
        """
        try:
            self.samples = max(1, samples)
            self.adc = ADC(Pin(pin_number))
            self.adc.atten(ADC.ATTN_11DB)
        except Exception as e:
            raise RuntimeError(
                f"Kunne ikke initialisere TemperatureSensor på pin {pin_number}: {e}"
            ) from e

    def read_voltage_mv(self) -> float:
        """
        Aflæser spændingen i millivolt som gennemsnit over flere målinger.

        Returns:
            float: Gennemsnitsspænding i mV.
        """
        total_mv = 0.0
        for _ in range(self.samples):
            total_mv += self.adc.read_uv() / 1000.0
        return total_mv / self.samples

    def read_temperature(self) -> float:
        """
        Aflæser sensoren og omregner spændingen til temperatur.

        Returns:
            float: Temperaturen i °C med én decimal. Returnerer 0.0 ved fejl.
        """
        try:
            millivolts = self.read_voltage_mv()
            temperature = REFERENCE_TEMPERATURE_C + (
                (REFERENCE_VOLTAGE_MV - millivolts) / SLOPE_MV_PER_C
            )
            return round(temperature, 1)

        except Exception as e:
            print(f"Fejl under temperaturmåling: {e}")
            return 0.0
