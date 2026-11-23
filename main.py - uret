"""SmartCare+ hovedprogram ."""
import time
import network
import ntptime
import ssl
from machine import Pin
from umqtt.simple import MQTTClient

# Dine sensor-moduler
from esp32_armbaand.sensors.pulsesensor import PulseSensor
from esp32_armbaand.sensors.lmt84 import TemperatureSensor
from esp32_armbaand.sensors.lipo_battery import LiPoBattery

WIFI_SSID, WIFI_PASS = "dit_ssid", "dit_password"
MQTT_HOST, MQTT_USER, MQTT_PASS = "din_broker", "din_bruger", "dit_password"

def main():
    print("Starter SmartCare+ system...")
    
    # Initialiser hardware med try-except (sikkerhed)
    try:
        motor = Pin(25, Pin.OUT)
        pulse_sensor = PulseSensor(pin_number=9)
        temp_sensor = TemperatureSensor(pin=36)
        battery = LiPoBattery(pin=35)
    except Exception as e:
        print(f"Fejl ved initialisering af hardware: {e}")
        return

    # Netværk og krypteret TLS opsætning
    client = None
    try:
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        wlan.connect(WIFI_SSID, WIFI_PASS)
        timeout = 15
        while not wlan.isconnected() and timeout > 0:
            time.sleep(1)
            timeout -= 1
            
        ntptime.settime()
        
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        with open("ca.der", "rb") as f:
            ctx.load_verify_locations(cadata=f.read())
            
        client = MQTTClient("smartcare_armbaand", MQTT_HOST, port=8883, user=MQTT_USER, password=MQTT_PASS, ssl=ctx)
        client.connect()
        print("Forbundet til Wi-Fi og MQTT med TLS!")
    except Exception as e:
        print(f"Netværksfejl: {e}")

    # Hovedløkke
    while True:
        try:
            # Hent data (måler puls i 10 sekunder som angivet)
            current_bpm = pulse_sensor.calculate_bpm(duration_sec=10)
            current_temp = temp_sensor.read_temperature()
            current_battery = battery.read_percentage()

            # Sammensæt payload med borger_id og dine sensorværdier
            payload = f'{{"borger_id": 1234, "puls": {current_bpm}, "temperatur": {current_temp}, "batteri": {current_battery}}}'

            print(f"Sendt data: {payload}")

            # Send over netværket via MQTT hvis forbundet
            if client:
                client.publish("smartcare/vitaldata", payload.encode())

            # Eksempel på sikkerhed: Vibrér hvis batteriet er lavt
            if current_battery < 15:
                motor.value(1)
                time.sleep_ms(500)
                motor.value(0)

            # 10s måling + 20s dvale = sendes hver 30. sek
            time.sleep(20)

        except Exception as e:
            print(f"Hovedløkke stødte på en fejl: {e}")
            time.sleep(5)  # Undgå overbelastning ved fejl

if __name__ == "__main__":
    main()
