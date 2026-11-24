"""
PulseSensor modul til SmartCare+ armbånd.
Håndterer aflæsning af World Famous Electronics PulseSensor via ADC på ESP32.
"""

import time

from machine import ADC, Pin


class PulseSensor:
    """
    Klasse til at aflæse og beregne Beats Per Minute (BPM) fra en analog PulseSensor.
    """

    def __init__(
        self,
        pin_number: int = 39,
        threshold_high: int = 2200,
        threshold_low: int = 1900,
    ):
        """
        Initialiserer sensoren med den angivne GPIO-pin og opsætter ADC.

        Args:
            pin_number (int): GPIO-pinnummeret som sensoren er forbundet til.
                Skal være en ADC1-pin (32-39), da ADC2 ikke virker sammen med WiFi.
            threshold_high (int): ADC-værdi der definerer toppen af et hjerteslag.
            threshold_low (int): ADC-værdi der definerer bunden, hvor slaget er forbi.

        Raises:
            RuntimeError: Hvis ADC ikke kan initialiseres på den angivne pin.
        """
        self.threshold_high = threshold_high
        self.threshold_low = threshold_low

        try:
            self.adc = ADC(Pin(pin_number))
            self.adc.atten(ADC.ATTN_11DB)
            self.adc.width(ADC.WIDTH_12BIT)
        except Exception as e:
            raise RuntimeError(
                f"Kunne ikke initialisere PulseSensor på pin {pin_number}: {e}"
            ) from e

    def calculate_bpm(self, duration_sec: int = 10) -> int:
        """
        Måler pulsen over en given tidsperiode og omregner det til BPM.
        Blokerer udførelsen i den angivne tid (standard 10 sekunder).

        Args:
            duration_sec (int): Antal sekunder der skal måles over.

        Returns:
            int: Den beregnede hjerterytme i Beats Per Minute. Returnerer 0 ved fejl.
        """
        beats = 0
        is_above_threshold = False
        end_time = time.ticks_add(time.ticks_ms(), duration_sec * 1000)

        try:
            # ticks_diff håndterer, at ticks_ms() løber rundt efter ca. 12 dage
            while time.ticks_diff(end_time, time.ticks_ms()) > 0:
                # Læs analog spænding fra sensoren (0-4095)
                signal_value = self.adc.read()

                # Simpel peak-detection algoritme
                if signal_value > self.threshold_high and not is_above_threshold:
                    beats += 1
                    is_above_threshold = True
                elif signal_value < self.threshold_low:
                    is_above_threshold = False

                # 20 ms delay giver en samplingsfrekvens på ca. 50Hz
                time.sleep_ms(20)

            # Udregn BPM ud fra antal slag i måleperioden
            bpm = int(beats * (60 / duration_sec))
            return bpm

        except Exception as e:
            print(f"Fejl under pulsmåling: {e}")
            return 0
