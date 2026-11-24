"""
MQTT modul til SmartCare+ armbånd.
Sender målinger til Raspberry Pi og modtager påmindelser over TLS (port 8883).

Protokol:
    smartcare/{device_id}/measurement  ->  "ID:1;HR:72;TEMP:33.4;BAT:87"
    smartcare/{device_id}/reminder     <-  "VIBRATE"
"""

import ssl

import ntptime
from umqtt.simple import MQTTClient

REMINDER_MESSAGE = b"VIBRATE"


class MQTTConnection:
    """
    Klasse til den krypterede MQTT-forbindelse mellem armbåndet og serveren.
    """

    def __init__(
        self,
        device_id: int,
        host: str,
        port: int,
        user: str,
        password: str,
        ca_file: str = "ca.der",
        on_reminder=None,
    ):
        """
        Gemmer forbindelsesoplysningerne. Selve forbindelsen oprettes med connect().

        Args:
            device_id (int): Armbåndets device_id i databasen.
            host (str): Adressen på MQTT-brokeren.
            port (int): Porten på MQTT-brokeren (8883 for TLS).
            user (str): Brugernavn til brokeren.
            password (str): Adgangskode til brokeren.
            ca_file (str): Sti til CA-certifikatet i DER-format.
            on_reminder (callable | None): Kaldes uden argumenter, når serveren
                sender en påmindelse.
        """
        self.device_id = device_id
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.ca_file = ca_file
        self.on_reminder = on_reminder

        self.measurement_topic = f"smartcare/{device_id}/measurement".encode()
        self.reminder_topic = f"smartcare/{device_id}/reminder".encode()
        self.client = None

    @property
    def is_connected(self) -> bool:
        """
        Fortæller om der er en aktiv forbindelse til brokeren.

        Returns:
            bool: True hvis forbindelsen er oprettet.
        """
        return self.client is not None

    def connect(self) -> None:
        """
        Synkroniserer uret, opretter TLS-forbindelsen og abonnerer på påmindelser.
        Kræver at der allerede er WiFi-forbindelse.

        Raises:
            OSError: Hvis brokeren ikke kan nås, eller certifikatet afvises.
        """
        # TLS skal kende klokken for at tjekke, om certifikatet er gyldigt
        ntptime.settime()

        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ssl_context.verify_mode = ssl.CERT_REQUIRED
        with open(self.ca_file, "rb") as ca_file:
            ssl_context.load_verify_locations(cadata=ca_file.read())

        client = MQTTClient(
            f"smartcare_wristband_{self.device_id}",
            self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            ssl=ssl_context,
        )
        client.set_callback(self._handle_message)
        client.connect()
        client.subscribe(self.reminder_topic, qos=1)
        self.client = client

    def disconnect(self) -> None:
        """
        Lukker forbindelsen, så connect() kan kaldes igen ved næste forsøg.
        """
        if self.client is None:
            return
        try:
            self.client.disconnect()
        except OSError:
            pass  # Forbindelsen er allerede væk
        self.client = None

    def send_measurement(self, pulse: int, temperature: float, battery: int) -> bool:
        """
        Sender én måling til serveren.

        Args:
            pulse (int): Pulsen i BPM.
            temperature (float): Hudtemperaturen i °C.
            battery (int): Batteriniveauet i procent.

        Returns:
            bool: True hvis målingen blev sendt. False hvis forbindelsen er tabt.
        """
        payload = f"ID:{self.device_id};HR:{pulse};TEMP:{temperature:.1f};BAT:{battery}"
        try:
            self.client.publish(self.measurement_topic, payload.encode(), qos=1)
            return True
        except OSError as e:
            print(f"Kunne ikke sende måling: {e}")
            self.disconnect()
            return False

    def check_messages(self) -> None:
        """
        Tjekker uden at blokere, om serveren har sendt en besked.
        Mistes forbindelsen, lukkes den, så den kan genoprettes.
        """
        try:
            self.client.check_msg()
        except OSError as e:
            print(f"MQTT-forbindelsen er tabt: {e}")
            self.disconnect()

    def _handle_message(self, topic: bytes, message: bytes) -> None:
        """
        Kaldes af umqtt, når der modtages en besked på et abonneret topic.

        Args:
            topic (bytes): Det topic beskeden blev sendt på.
            message (bytes): Beskedens indhold.
        """
        if topic == self.reminder_topic and message == REMINDER_MESSAGE:
            if self.on_reminder is not None:
                self.on_reminder()
        else:
            print(f"Ukendt MQTT-besked på {topic}: {message}")
