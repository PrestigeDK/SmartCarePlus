"""
Hovedprogram til SmartCare+ pilleboks.
Modtager kommandoer fra Raspberry Pi over UART, udleverer medicin med stepmotoren
og sender personalets RFID-scanninger til serveren, som afgør om de godkendes.
"""

import time

from machine import reset

from communication.uart_connection import UARTConnection
from components.lcd_display import LCDDisplay
from components.rfid_rc522 import RFIDReader
from components.stepper_motor import StepperMotor

DISPENSE_STEPS = 512
MAX_DISPENSE_ATTEMPTS = 3
RETRY_DELAY_MS = 1000
MESSAGE_DELAY_MS = 2000
RESTART_DELAY_MS = 3000
LOOP_DELAY_MS = 100
# Læseren ser ikke en brik i hver løkke, selvom den holdes stille.
# Først når brikken ikke er set i så lang tid, regnes den for fjernet
CARD_REMOVED_MS = 1000
# UART til Pi'en tager USB/REPL-pinnene (GPIO1/3). Pausen giver tid til at
# afbryde med Ctrl-C eller mpremote, før REPL forsvinder
STARTUP_DELAY_SEC = 3


def show_ready(lcd: LCDDisplay) -> None:
    """
    Viser standardbeskeden, når pilleboksen venter.

    Args:
        lcd (LCDDisplay): Displayet beskeden vises på.
    """
    lcd.show_message("SmartCare+", "Klar", "Venter på dosis...")


def restart(lcd: LCDDisplay) -> None:
    """
    Viser en fejlbesked og genstarter ESP32'en.

    Args:
        lcd (LCDDisplay): Displayet beskeden vises på.
    """
    lcd.show_message("Fejl!", "Genstarter system...")
    time.sleep_ms(RESTART_DELAY_MS)
    reset()


def dispense(motor: StepperMotor, lcd: LCDDisplay) -> bool:
    """
    Drejer karrusellen én position. Prøver igen op til MAX_DISPENSE_ATTEMPTS gange.

    Args:
        motor (StepperMotor): Motoren der drejer karrusellen.
        lcd (LCDDisplay): Displayet der viser forsøgene.

    Returns:
        bool: True hvis medicinen blev udleveret.
    """
    for attempt in range(1, MAX_DISPENSE_ATTEMPTS + 1):
        try:
            lcd.show_message(
                "Udleverer medicin", f"Forsøg {attempt}/{MAX_DISPENSE_ATTEMPTS}"
            )
            motor.rotate(DISPENSE_STEPS, clockwise=True)
            return True
        except Exception as e:
            print(f"Fejl ved udlevering (forsøg {attempt}): {e}")
            time.sleep_ms(RETRY_DELAY_MS)

    return False


def handle_command(
    command: str, motor: StepperMotor, lcd: LCDDisplay, uart: UARTConnection
) -> None:
    """
    Udfører én kommando fra Raspberry Pi.

    Args:
        command (str): Kommandoen, fx "DISPENSE:12" eller "ACCESS:OK".
        motor (StepperMotor): Motoren der drejer karrusellen.
        lcd (LCDDisplay): Displayet der viser status.
        uart (UARTConnection): Forbindelsen svaret sendes på.
    """
    if command.startswith("DISPENSE:"):
        dose_id = command[len("DISPENSE:") :]
        if not dose_id.isdigit():
            print(f"Ugyldigt dose_id: {command}")
            return

        if dispense(motor, lcd):
            uart.send(f"DISPENSED:{dose_id}")
            lcd.show_message("Medicin klar", "Hent venligst")
        else:
            print(f"Udlevering af dosis {dose_id} fejlede efter flere forsøg")
            uart.send(f"ERROR:{dose_id}")
            restart(lcd)

    elif command == "ACCESS:OK":
        lcd.show_message("Personale", "Godkendt")

    elif command == "ACCESS:DENIED":
        lcd.show_message("Ukendt kort", "Adgang nægtet")

    else:
        print(f"Ukendt kommando: {command}")
        return

    time.sleep_ms(MESSAGE_DELAY_MS)
    show_ready(lcd)


def main() -> None:
    """
    Initialiserer hardware og kører hovedløkken. Ved uventede fejl genstartes ESP32'en.
    """
    try:
        lcd = LCDDisplay()
    except RuntimeError as e:
        print(f"Fejl ved initialisering af LCD: {e}")
        return

    # LCD'en sættes op først, så opstart og fejl kan ses uden USB eller Pi
    lcd.show_message("SmartCare+", "Starter...")
    print(f"Starter SmartCare+ pilleboks om {STARTUP_DELAY_SEC} sek. Ctrl-C afbryder.")
    time.sleep(STARTUP_DELAY_SEC)

    try:
        lcd.show_message("SmartCare+", "Starter RFID...")
        rfid = RFIDReader()
        lcd.show_message("SmartCare+", "Starter motor...")
        motor = StepperMotor()
        lcd.show_message("SmartCare+", "Starter UART...")
        uart = UARTConnection()
    except RuntimeError as e:
        print(f"Fejl ved initialisering af hardware: {e}")
        lcd.show_message("Fejl ved opstart", str(e)[:20], str(e)[20:40], str(e)[40:60])
        return

    show_ready(lcd)
    last_uid = None
    last_seen = time.ticks_ms()

    while True:
        try:
            # 1. Kommandoer fra Raspberry Pi
            command = uart.read_line()
            if command:
                handle_command(command.upper(), motor, lcd, uart)

            # 2. Personalets RFID-brik. Serveren afgør, om den godkendes
            uid = rfid.read_uid()
            if uid:
                # Samme brik sendes kun igen, når den har været fjernet fra læseren
                is_new_scan = (
                    uid != last_uid
                    or time.ticks_diff(time.ticks_ms(), last_seen) > CARD_REMOVED_MS
                )
                if is_new_scan:
                    uart.send(f"RFID:{uid}")
                    lcd.show_message("Kort scannet", "Kontrollerer...")
                    time.sleep_ms(MESSAGE_DELAY_MS)
                last_uid = uid
                last_seen = time.ticks_ms()

        except Exception as e:
            print(f"Kritisk fejl i hovedløkken: {e}")
            restart(lcd)

        time.sleep_ms(LOOP_DELAY_MS)


if __name__ == "__main__":
    main()
