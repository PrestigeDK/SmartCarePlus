"""
Stepmotor modul til SmartCare+ pilleboks.
Håndterer styring af en 28BYJ-48 stepmotor via ULN2003-driver på ESP32.
"""

import time

from machine import Pin

# 28BYJ-48 har 32 fuldtrin pr. omgang på motoren og et gear på ca. 1:63,68.
# Det giver 2037,9 trin pr. omgang på akslen, så 2048 ville dreje lidt for langt
STEPS_PER_REVOLUTION = 2038

# Fuldstep med én spole ad gangen
STEP_SEQUENCE = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


class StepperMotor:
    """
    Klasse til at dreje pilleboksens karrusel med en stepmotor.
    """

    def __init__(self, pin_numbers: tuple = (16, 17, 18, 19), step_delay_ms: int = 2):
        """
        Initialiserer de fire styrepins (IN1-IN4 på ULN2003) og slukker spolerne.

        Args:
            pin_numbers (tuple): GPIO-pinnumrene for IN1, IN2, IN3 og IN4.
            step_delay_ms (int): Pause mellem hvert trin. Lavere giver hurtigere motor.

        Raises:
            RuntimeError: Hvis pins ikke kan initialiseres.
        """
        self.step_delay_ms = step_delay_ms
        # Husker hvilken spole der var tændt sidst, så næste drejning fortsætter
        # præcis derfra og hverken springer et trin over eller tager et ekstra
        self.phase = 0

        try:
            self.pins = [Pin(number, Pin.OUT) for number in pin_numbers]
        except Exception as e:
            raise RuntimeError(f"Kunne ikke initialisere StepperMotor: {e}") from e

        self.release()

    def rotate(self, steps: int, clockwise: bool = True) -> None:
        """
        Drejer motoren og slukker spolerne bagefter, så motoren ikke bliver varm.

        Args:
            steps (int): Antal trin. STEPS_PER_REVOLUTION svarer til én omgang.
            clockwise (bool): True for med uret, False for mod uret.
        """
        direction = 1 if clockwise else -1

        try:
            for _ in range(steps):
                self.phase = (self.phase + direction) % len(STEP_SEQUENCE)
                for pin, value in zip(self.pins, STEP_SEQUENCE[self.phase]):
                    pin.value(value)
                time.sleep_ms(self.step_delay_ms)
        finally:
            self.release()

    def release(self) -> None:
        """
        Slukker alle spoler.
        """
        for pin in self.pins:
            pin.value(0)
