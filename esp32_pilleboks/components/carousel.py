"""
Karrusel modul til SmartCare+ pilleboks.
Holder styr på hvilket af de fire rum der står under hullet i låget,
og drejer altid fremad til det næste rum, der skal bruges.

Rummene i drejeretningen:
    0 = nød-rum (kun akutte doser godkendt af personale)
    1, 2, 3 = rum til planlagte doser

Positionen gemmes i en fil, så pilleboksen husker den efter en genstart.
Står karrusellen forkert, drejes den i hånden, så rum 3 står under hullet,
og filen slettes i Thonny. Så starter den forfra.
"""

import json

from components.stepper_motor import STEPS_PER_REVOLUTION, StepperMotor

COMPARTMENTS = 4
URGENT_COMPARTMENT = 0
# Start på det sidste planlagte rum, så nød-rummet ikke står åbent fra start
START_COMPARTMENT = 3
STATE_FILE = "carousel_state.json"


def _steps_to(compartment: int) -> int:
    """
    Antal trin fra rum 0 til det givne rum, afrundet til et helt trin.
    Positionen beregnes altid fra rum 0, så afrundingen ikke hober sig op.

    Args:
        compartment (int): Rummets nummer. Må gerne være over 3 efter en hel omgang.

    Returns:
        int: Antal trin fra rum 0.
    """
    return (compartment * STEPS_PER_REVOLUTION + COMPARTMENTS // 2) // COMPARTMENTS


class Carousel:
    """
    Klasse til at dreje pilleboksens karrusel hen til det rigtige rum.
    """

    def __init__(self, motor: StepperMotor, state_file: str = STATE_FILE):
        """
        Indlæser den gemte position, eller bruger START_COMPARTMENT første gang.

        Args:
            motor (StepperMotor): Motoren der drejer karrusellen.
            state_file (str): Filen positionen gemmes i på ESP32'en.
        """
        self.motor = motor
        self.state_file = state_file
        self.compartment = self._load()

    def move_to_next_scheduled(self) -> int:
        """
        Drejer fremad til det næste rum til planlagte doser. Nød-rummet springes over.

        Returns:
            int: Det rum der nu står under hullet.
        """
        target = (self.compartment + 1) % COMPARTMENTS
        if target == URGENT_COMPARTMENT:
            target = (target + 1) % COMPARTMENTS
        self._move_to(target)
        return self.compartment

    def move_to_urgent(self) -> int:
        """
        Drejer fremad til nød-rummet. Står det der allerede, drejes der ikke.

        Returns:
            int: Det rum der nu står under hullet.
        """
        self._move_to(URGENT_COMPARTMENT)
        return self.compartment

    def _move_to(self, target: int) -> None:
        """
        Drejer fremad til det givne rum og gemmer den nye position.

        Args:
            target (int): Rummets nummer (0-3).
        """
        compartments_ahead = (target - self.compartment) % COMPARTMENTS
        steps = _steps_to(self.compartment + compartments_ahead) - _steps_to(
            self.compartment
        )
        self.motor.rotate(steps, clockwise=True)
        self.compartment = target
        self._save()

    def _load(self) -> int:
        """
        Læser den gemte position.

        Returns:
            int: Rummet under hullet, eller START_COMPARTMENT hvis filen mangler.
        """
        try:
            with open(self.state_file) as file:
                compartment = json.load(file)["compartment"]
            if 0 <= compartment < COMPARTMENTS:
                return compartment
        except (OSError, ValueError, KeyError):
            pass  # Filen findes ikke endnu eller er ugyldig
        return START_COMPARTMENT

    def _save(self) -> None:
        """
        Gemmer positionen, så den huskes efter en genstart.
        """
        try:
            with open(self.state_file, "w") as file:
                json.dump({"compartment": self.compartment}, file)
        except OSError as e:
            print(f"Kunne ikke gemme karrusellens position: {e}")
