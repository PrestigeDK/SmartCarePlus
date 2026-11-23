"""LiPo batteri."""
from machine import ADC, Pin

class LiPoBattery:
    """Klasse til LiPo batteri procent (0-100%)."""
    def __init__(self, pin: int = 35):
        try:
            self.adc = ADC(Pin(pin))
            self.adc.atten(ADC.ATTN_11DB)
            self.min_val, self.max_val = 1815, 2349
        except Exception as e:
            raise RuntimeError(f"Fejl ved init af batteri: {e}")

    def read_percentage(self) -> int:
        """Omregner ADC til batteri-procent."""
        try:
            raw = self.adc.read()
            if raw <= self.min_val: return 0
            if raw >= self.max_val: return 100
            return int(((raw - self.min_val) / (self.max_val - self.min_val)) * 100)
        except Exception:
            return 0
