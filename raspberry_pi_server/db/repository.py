"""Validering af beskeder og alle forespørgsler til databasen.

Alle beskeder tjekkes med regex, før de gemmes. SQL skrives som t-strings,
så psycopg sender værdierne som parametre og ikke som tekst,
hvilket beskytter mod SQL injection. Hver funktion åbner en forbindelse,
kører én sætning og lukker forbindelsen igen.
"""

import re
from string.templatelib import Template

from db.connection import get_connection

MEASUREMENT = re.compile(
    r"^ID:(?P<device_id>\d{1,4});HR:(?P<pulse>\d{2,3});"
    r"TEMP:(?P<skin_temperature>\d{2}\.\d);BAT:(?P<battery>\d{1,3})$"
)
RFID = re.compile(r"^RFID:(?!00(?: 00){3}$)(?P<uid>[0-9A-F]{2}(?: [0-9A-F]{2}){3})$")
RECEIPT = re.compile(r"^UDLEVERET:(?P<dose_id>\d+)$")

PULSE_MIN, PULSE_MAX = 20, 250
TEMP_MIN, TEMP_MAX = 20.0, 45.0


def validate_measurement(message: str) -> dict | None:
    """Returnerer målingen som dict, eller None hvis den er ugyldig.
    Fx "ID:1;HR:72;TEMP:33.4;BAT:87".
    """
    match = MEASUREMENT.fullmatch(message)
    if match is None:
        return None

    pulse = int(match["pulse"])
    skin_temperature = float(match["skin_temperature"])
    battery = int(match["battery"])
    if not (
        PULSE_MIN <= pulse <= PULSE_MAX
        and TEMP_MIN <= skin_temperature <= TEMP_MAX
        and battery <= 100
    ):
        return None

    return {
        "device_id": int(match["device_id"]),
        "pulse": pulse,
        "skin_temperature": skin_temperature,
        "battery": battery,
    }


def validate_rfid(message: str) -> str | None:
    """Returnerer brikkens UID, eller None hvis beskeden er ugyldig.
    (?!...) afviser "00 00 00 00", som RC522 sender ved fejllæsning.
    """
    match = RFID.fullmatch(message)
    return match["uid"] if match else None


def validate_receipt(message: str) -> int | None:
    """
    Returnerer dose_id fra pilleboksens kvittering, fx "UDLEVERET:12", eller None.
    """
    match = RECEIPT.fullmatch(message)
    return int(match["dose_id"]) if match else None


def _execute(query: Template) -> None:
    with get_connection() as conn:
        conn.execute(query)


def _fetch_one(query: Template) -> dict | None:
    with get_connection() as conn:
        return conn.execute(query).fetchone()


def _fetch_all(query: Template) -> list[dict]:
    with get_connection() as conn:
        return conn.execute(query).fetchall()


def save_measurement(measurement: dict) -> None:
    _execute(
        t"INSERT INTO measurement (device_id, pulse, skin_temperature, battery) "
        t"VALUES ({measurement['device_id']}, {measurement['pulse']}, "
        t"{measurement['skin_temperature']}, {measurement['battery']})"
    )


def save_rfid_scan(device_id: int, uid: str, employee_id: int | None) -> None:
    """Gemmer alle scanninger, også de afviste."""
    approved = employee_id is not None
    _execute(
        t"INSERT INTO rfid_scan (employee_id, device_id, uid, approved) "
        t"VALUES ({employee_id}, {device_id}, {uid}, {approved})"
    )


def register_dispensing(dose_id: int, approved_by: int | None = None) -> None:
    """
    Databasen afviser ukendte, for tidlige, dobbelte og ikke godkendte akutte doser.
    """
    _execute(t"CALL register_dispensing({dose_id}, {approved_by})")


def find_employee(username: str) -> dict | None:
    """Bruges ved login."""
    return _fetch_one(
        t"SELECT employee_id, name, role, password_hash FROM employee WHERE username = {username}"
    )


def find_employee_by_rfid(uid: str) -> int | None:
    """Kun sundhedspersonale kan åbne pilleboksen."""
    row = _fetch_one(
        t"SELECT employee_id FROM employee WHERE rfid_uid = {uid} AND role = 'health_staff'"
    )
    return row["employee_id"] if row else None


def get_wristband(citizen_id: int) -> int | None:
    row = _fetch_one(
        t"SELECT device_id FROM device WHERE citizen_id = {citizen_id} AND type = 'wristband'"
    )
    return row["device_id"] if row else None


def get_due_doses() -> list[dict]:
    """
    Doser hvis tidspunkt er nået inden for de sidste 10 min.
    Derefter bliver de en alarm.
    """
    return _fetch_all(t"SELECT d.dose_id, d.citizen_id FROM dose d ")
