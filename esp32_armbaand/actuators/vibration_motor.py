"""
Vibrationsmotor modul til SmartCare+ armbånd.
Håndterer styring af FIT0774 vibrationsmotor via en digital GPIO-pin på ESP32.
"""

import time

from machine import Pin


class VibrationMotor:
    """
    Klasse til at give brugeren besked ved hjælp af vibrationer.
    """

    def __init__(self, pin_number: int = 25):
        """
        Initialiserer motoren på den angivne GPIO-pin og slukker den.

        Args:
            pin_number (int): GPIO-pinnummeret som motoren styres fra.

        Raises:
            RuntimeError: Hvis pinnen ikke kan initialiseres.
        """
        try:
            self.pin = Pin(pin_number, Pin.OUT)
            self.pin.value(0)
        except Exception as e:
            raise RuntimeError(
                f"Kunne ikke initialisere VibrationMotor på pin {pin_number}: {e}"
            ) from e

    def vibrate(self, duration_ms: int = 500) -> None:
        """
        Vibrerer én gang. Blokerer udførelsen i den angivne tid.

        Args:
            duration_ms (int): Hvor længe motoren skal vibrere i millisekunder.
        """
        self.pin.value(1)
        time.sleep_ms(duration_ms)
        self.pin.value(0)

    def remind(self, pulses: int = 3, duration_ms: int = 300, pause_ms: int = 200):
        """
        Vibrerer flere gange i træk som påmindelse om at tage medicin.

        Args:
            pulses (int): Antal vibrationer.
            duration_ms (int): Længden af hver vibration i millisekunder.
            pause_ms (int): Pausen mellem vibrationerne i millisekunder.
        """
        for _ in range(pulses):
            self.vibrate(duration_ms)
            time.sleep_ms(pause_ms)
