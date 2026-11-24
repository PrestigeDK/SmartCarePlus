"""
LMT84 modul til SmartCare+ armbånd.
Håndterer aflæsning af hudtemperatur fra en analog LMT84-sensor via ADC på ESP32.
"""

from machine import ADC, Pin

# Fra LMT84-databladet: 870,6 mV ved 30 °C, og spændingen falder 5,506 mV pr. °C
REFERENCE_TEMPERATURE_C = 30
REFERENCE_VOLTAGE_MV = 870.6
SLOPE_MV_PER_C = 5.506


class TemperatureSensor:
    """
    Klasse til at aflæse hudtemperaturen i °C fra en LMT84-sensor.
    """

    def __init__(self, pin_number: int = 36):
        """
        Initialiserer sensoren med den angivne GPIO-pin og opsætter ADC.

        Args:
            pin_number (int): GPIO-pinnummeret som sensoren er forbundet til.

        Raises:
            RuntimeError: Hvis ADC ikke kan initialiseres på den angivne pin.
        """
        try:
            self.adc = ADC(Pin(pin_number))
            self.adc.atten(ADC.ATTN_11DB)
        except Exception as e:
            raise RuntimeError(
                f"Kunne ikke initialisere TemperatureSensor på pin {pin_number}: {e}"
            ) from e

    def read_temperature(self) -> float:
        """
        Aflæser sensoren og omregner spændingen til temperatur.

        Returns:
            float: Temperaturen i °C med én decimal. Returnerer 0.0 ved fejl.
        """
        try:
            # read_uv() bruger ESP32'ens fabrikskalibrering og er mere præcis end read()
            millivolts = self.adc.read_uv() / 1000
            temperature = REFERENCE_TEMPERATURE_C + (
                (REFERENCE_VOLTAGE_MV - millivolts) / SLOPE_MV_PER_C
            )
            return round(temperature, 1)

        except Exception as e:
            print(f"Fejl under temperaturmåling: {e}")
            return 0.0
