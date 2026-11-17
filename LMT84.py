"""LMT84 temperatursensor."""
from machine import ADC, Pin

class TemperatureSensor:
    """Klasse til LMT84 temperatur."""
    def __init__(self, pin: int = 36):
        try:
            self.adc = ADC(Pin(pin))
            self.adc.atten(ADC.ATTN_11DB)
        except Exception as e:
            raise RuntimeError(f"Fejl ved init af temp-sensor: {e}")

    def read_temperature(self) -> float:
        """Aflæser og returnerer temperatur i °C for LMT84."""
        try:
            mv = (self.adc.read() / 4095.0) * 3300.0
            return round((1015.0 - mv) / 5.58 + 30.0, 2)
        except Exception:
            return 0.0
