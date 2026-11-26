"""
Hovedprogram til SmartCare+ armbånd.
Måler puls, hudtemperatur og batteri, sender målingerne til serveren over MQTT
og vibrerer, når serveren sender en påmindelse om medicin.
"""

import time

import config
from actuators.vibration_motor import VibrationMotor
from communication.mqtt_connection import MQTTConnection
from communication.wifi_connection import connect_wifi
from sensors.lipo_battery import LiPoBattery
from sensors.lmt87 import TemperatureSensor
from sensors.pulsesensor import PulseSensor

# GPIO-pins jf. KiCad-diagrammet armbandv3. Analoge sensorer skal sidde på ADC1
# (32-39), da ADC2 ikke virker sammen med WiFi
PULSE_PIN = 39
TEMPERATURE_PIN = 36
BATTERY_PIN = 35
VIBRATION_PIN = 25

MEASUREMENT_DURATION_SEC = 10
SEND_INTERVAL_SEC = 30
LOW_BATTERY_PERCENT = 15
ERROR_DELAY_SEC = 5
MESSAGE_CHECK_MS = 100


def connect(mqtt_connection: MQTTConnection) -> bool:
    """
    Forbinder til WiFi og derefter til MQTT-brokeren.

    Args:
        mqtt_connection (MQTTConnection): Forbindelsen der skal oprettes.

    Returns:
        bool: True hvis begge forbindelser blev oprettet.
    """
    try:
        connect_wifi(config.WIFI_SSID, config.WIFI_PASSWORD)
        mqtt_connection.connect()
        print("Forbundet til WiFi og MQTT med TLS")
        return True
    except Exception as e:
        print(f"Netværksfejl: {e}")
        mqtt_connection.disconnect()
        return False


def wait_for_messages(mqtt_connection: MQTTConnection, duration_sec: int) -> None:
    """
    Venter i den angivne tid og tjekker imens løbende for påmindelser.

    Args:
        mqtt_connection (MQTTConnection): Forbindelsen der tjekkes for beskeder.
        duration_sec (int): Antal sekunder der ventes.
    """
    end_time = time.ticks_add(time.ticks_ms(), duration_sec * 1000)
    while time.ticks_diff(end_time, time.ticks_ms()) > 0:
        if mqtt_connection.is_connected:
            mqtt_connection.check_messages()
        time.sleep_ms(MESSAGE_CHECK_MS)


def main() -> None:
    """
    Initialiserer hardware og netværk og kører hovedløkken.
    Hver løkke måler i 10 sekunder og venter derefter, så der sendes hvert 30. sekund.
    """
    print("Starter SmartCare+ armbånd...")

    try:
        pulse_sensor = PulseSensor(pin_number=PULSE_PIN)
        temperature_sensor = TemperatureSensor(pin_number=TEMPERATURE_PIN)
        battery = LiPoBattery(pin_number=BATTERY_PIN)
        vibration_motor = VibrationMotor(pin_number=VIBRATION_PIN)
    except RuntimeError as e:
        print(f"Fejl ved initialisering af hardware: {e}")
        return

    mqtt_connection = MQTTConnection(
        device_id=config.DEVICE_ID,
        host=config.MQTT_HOST,
        port=config.MQTT_PORT,
        user=config.MQTT_USER,
        password=config.MQTT_PASSWORD,
        ca_file=config.MQTT_CA_FILE,
        on_reminder=vibration_motor.remind,
    )

    while True:
        try:
            # Genopret forbindelsen, hvis den er tabt
            if not mqtt_connection.is_connected:
                connect(mqtt_connection)

            pulse = pulse_sensor.calculate_bpm(duration_sec=MEASUREMENT_DURATION_SEC)
            temperature = temperature_sensor.read_temperature()
            battery_percent = battery.read_percentage()
            print(f"Måling: {pulse} BPM, {temperature} °C, {battery_percent} %")

            # Sensorerne returnerer 0 ved fejl, og serveren ville afvise målingen
            if pulse == 0 or temperature == 0.0:
                print("Ugyldig måling, sendes ikke")
            elif mqtt_connection.is_connected:
                mqtt_connection.send_measurement(pulse, temperature, battery_percent)

            if battery_percent < LOW_BATTERY_PERCENT:
                vibration_motor.vibrate(duration_ms=500)

            wait_for_messages(
                mqtt_connection, SEND_INTERVAL_SEC - MEASUREMENT_DURATION_SEC
            )

        except Exception as e:
            print(f"Hovedløkken stødte på en fejl: {e}")
            time.sleep(ERROR_DELAY_SEC)  # Undgå overbelastning ved gentagne fejl


if __name__ == "__main__":
    main()
