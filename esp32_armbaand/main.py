import time

from sensors.pulsesensor import PulseSensor

# from sensors.lmt87 import TemperatureSensor
# from network.mqtt_client import MQTTClient


def main():
    # Initialiser sensor på en analog pin, f.eks. GPIO 34 (ADC1)
    pulse_sensor = PulseSensor(pin_number=34)
    # temp_sensor = TemperatureSensor(pin_number=35)
    # mqtt = MQTTClient(...)

    while True:
        try:
            # Hent data (måler i 10 sekunder)
            current_bpm = pulse_sensor.calculate_bpm(duration_sec=10)
            # current_temp = temp_sensor.read_temperature()

            # Sammensæt payload
            payload = {
                "borger_id": 1234,
                "puls": current_bpm,
                # "temperatur": current_temp
            }

            # Send over netværket via MQTT
            # mqtt.publish("smartcare/vitaldata", payload)
            print(f"Sendt data: {payload}")

            # 10s måling + 20s dvale = sendes hver 30. sek
            time.sleep(20)

        except Exception as e:
            print(f"Hovedløkke stødte på en fejl: {e}")
            time.sleep(5)  # Undgå at overbelaste ved gentagne fejl


if __name__ == "__main__":
    main()
