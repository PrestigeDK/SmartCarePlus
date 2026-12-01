"""
Validering af beskeder og alle forespørgsler til databasen.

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
# (?!...) afviser "00 00 00 00", som RC522 sender ved fejllæsning
RFID = re.compile(r"^RFID:(?!00(?: 00){3}$)(?P<uid>[0-9A-F]{2}(?: [0-9A-F]{2}){3})$")
DISPENSED = re.compile(r"^DISPENSED:(?P<dose_id>\d+)$")
DISPENSE_ERROR = re.compile(r"^ERROR:(?P<dose_id>\d+)$")

PULSE_MIN, PULSE_MAX = 20, 250
TEMPERATURE_MIN, TEMPERATURE_MAX = 20.0, 45.0
MEASUREMENT_LIMIT = 100


# ---------- Validering ----------


def validate_measurement(message: str) -> dict | None:
    """
    Validerer en måling fra armbåndet.

    Args:
        message (str): Beskeden, fx "ID:1;HR:72;TEMP:33.4;BAT:87".

    Returns:
        dict | None: Målingen med device_id, pulse, skin_temperature og battery,
            eller None hvis beskeden er ugyldig eller uden for grænserne.
    """
    match = MEASUREMENT.fullmatch(message)
    if match is None:
        return None

    pulse = int(match["pulse"])
    skin_temperature = float(match["skin_temperature"])
    battery = int(match["battery"])
    if not (
        PULSE_MIN <= pulse <= PULSE_MAX
        and TEMPERATURE_MIN <= skin_temperature <= TEMPERATURE_MAX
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
    """
    Validerer en RFID-scanning fra pilleboksen.

    Args:
        message (str): Beskeden, fx "RFID:A1 B2 C3 D4".

    Returns:
        str | None: Brikkens UID, fx "A1 B2 C3 D4", eller None hvis den er ugyldig.
    """
    match = RFID.fullmatch(message)
    return match["uid"] if match else None


def validate_dispensed(message: str) -> int | None:
    """
    Validerer pilleboksens kvittering for en udleveret dosis.

    Args:
        message (str): Beskeden, fx "DISPENSED:12".

    Returns:
        int | None: dose_id, eller None hvis beskeden er ugyldig.
    """
    match = DISPENSED.fullmatch(message)
    return int(match["dose_id"]) if match else None


def validate_dispense_error(message: str) -> int | None:
    """
    Validerer pilleboksens besked om, at en udlevering er fejlet.

    Args:
        message (str): Beskeden, fx "ERROR:12".

    Returns:
        int | None: dose_id, eller None hvis beskeden er ugyldig.
    """
    match = DISPENSE_ERROR.fullmatch(message)
    return int(match["dose_id"]) if match else None


# ---------- Hjælpefunktioner ----------


def _execute(query: Template) -> None:
    """Kører én sætning uden at returnere noget."""
    with get_connection() as conn:
        conn.execute(query)


def _fetch_one(query: Template) -> dict | None:
    """Kører én forespørgsel og returnerer første række, eller None."""
    with get_connection() as conn:
        return conn.execute(query).fetchone()


def _fetch_all(query: Template) -> list[dict]:
    """Kører én forespørgsel og returnerer alle rækker."""
    with get_connection() as conn:
        return conn.execute(query).fetchall()


# ---------- Skrivning ----------


def save_measurement(measurement: dict) -> None:
    """
    Gemmer en valideret måling.

    Args:
        measurement (dict): Målingen fra validate_measurement().
    """
    _execute(
        t"INSERT INTO measurement (device_id, pulse, skin_temperature, battery) "
        t"VALUES ({measurement['device_id']}, {measurement['pulse']}, "
        t"{measurement['skin_temperature']}, {measurement['battery']})"
    )


def save_rfid_scan(device_id: int, uid: str, employee_id: int | None) -> None:
    """
    Gemmer en RFID-scanning. Alle scanninger gemmes, også de afviste.

    Args:
        device_id (int): Pilleboksens device_id.
        uid (str): Brikkens UID.
        employee_id (int | None): Medarbejderen, eller None hvis brikken er ukendt.
    """
    approved = employee_id is not None
    _execute(
        t"INSERT INTO rfid_scan (employee_id, device_id, uid, approved) "
        t"VALUES ({employee_id}, {device_id}, {uid}, {approved})"
    )


def register_dispensing(dose_id: int, approved_by: int | None = None) -> None:
    """
    Registrerer en udlevering. Databasen afviser ukendte, for tidlige, dobbelte
    og ikke godkendte akutte doser.

    Args:
        dose_id (int): Dosen der udleveres.
        approved_by (int | None): Medarbejderen der godkender en akut dosis.

    Raises:
        psycopg.Error: Hvis databasen afviser udleveringen.
    """
    _execute(t"CALL register_dispensing({dose_id}, {approved_by})")


# ---------- Medarbejdere og enheder ----------


def find_employee(username: str) -> dict | None:
    """
    Finder en medarbejder ved login.

    Args:
        username (str): Brugernavnet.

    Returns:
        dict | None: employee_id, name, role og password_hash, eller None.
    """
    return _fetch_one(
        t"SELECT employee_id, name, role, password_hash "
        t"FROM employee WHERE username = {username}"
    )


def find_employee_by_rfid(uid: str) -> int | None:
    """
    Finder sundhedspersonale ud fra RFID-brik. Kun de kan åbne pilleboksen.

    Args:
        uid (str): Brikkens UID.

    Returns:
        int | None: employee_id, eller None hvis brikken ikke tilhører
            sundhedspersonale.
    """
    row = _fetch_one(
        t"SELECT employee_id FROM employee "
        t"WHERE rfid_uid = {uid} AND role = 'health_staff'"
    )
    return row["employee_id"] if row else None


def get_wristband(citizen_id: int) -> int | None:
    """
    Finder borgerens armbånd.

    Args:
        citizen_id (int): Borgeren.

    Returns:
        int | None: Armbåndets device_id, eller None hvis borgeren intet armbånd har.
    """
    row = _fetch_one(
        t"SELECT device_id FROM device "
        t"WHERE citizen_id = {citizen_id} AND type = 'wristband'"
    )
    return row["device_id"] if row else None


# ---------- Doser ----------


def get_due_doses(pillbox_id: int) -> list[dict]:
    """
    Finder pilleboksens ikke-akutte doser, hvis tidspunkt er nået inden for de
    sidste 10 min. Derefter bliver de en alarm i stedet.

    Args:
        pillbox_id (int): Pilleboksens device_id.

    Returns:
        list[dict]: Doser med dose_id og citizen_id.
    """
    return _fetch_all(
        t"SELECT d.dose_id, d.citizen_id FROM dose d "
        t"JOIN device p ON p.citizen_id = d.citizen_id "
        t"LEFT JOIN dispensing x ON x.dose_id = d.dose_id "
        t"WHERE p.device_id = {pillbox_id} AND x.dose_id IS NULL AND NOT d.urgent "
        t"AND d.scheduled_at BETWEEN now() - INTERVAL '10 minutes' AND now() "
        t"ORDER BY d.scheduled_at"
    )


def is_urgent_dose(dose_id: int) -> bool:
    """
    Tjekker om en dosis er akut. Akutte doser ligger i pilleboksens nød-rum.

    Args:
        dose_id (int): Dosen.

    Returns:
        bool: True hvis dosen er akut.
    """
    row = _fetch_one(t"SELECT urgent FROM dose WHERE dose_id = {dose_id}")
    return bool(row and row["urgent"])


def get_pending_urgent_dose(pillbox_id: int) -> int | None:
    """
    Finder den ældste akutte dosis, der venter på godkendelse fra personalet.

    Args:
        pillbox_id (int): Pilleboksens device_id.

    Returns:
        int | None: dose_id, eller None hvis ingen akut dosis venter.
    """
    row = _fetch_one(
        t"SELECT d.dose_id FROM dose d "
        t"JOIN device p ON p.citizen_id = d.citizen_id "
        t"LEFT JOIN dispensing x ON x.dose_id = d.dose_id "
        t"WHERE p.device_id = {pillbox_id} AND x.dose_id IS NULL AND d.urgent "
        t"AND d.scheduled_at <= now() "
        t"ORDER BY d.scheduled_at LIMIT 1"
    )
    return row["dose_id"] if row else None


# ---------- REST API ----------


def check_database() -> None:
    """
    Tjekker at databasen svarer. Bruges af health check.

    Raises:
        psycopg.Error: Hvis databasen ikke kan nås.
    """
    _execute(t"SELECT 1")


def get_citizens() -> list[dict]:
    """
    Henter alle borgere.

    Returns:
        list[dict]: Borgere med citizen_id og name.
    """
    return _fetch_all(t"SELECT citizen_id, name FROM citizen ORDER BY name")


def get_measurements(citizen_id: int) -> list[dict]:
    """
    Henter borgerens seneste målinger, nyeste først.

    Args:
        citizen_id (int): Borgeren.

    Returns:
        list[dict]: Målinger med measured_at, pulse, skin_temperature og battery.
    """
    return _fetch_all(
        t"SELECT m.measured_at, m.pulse, m.skin_temperature, m.battery "
        t"FROM measurement m JOIN device d ON d.device_id = m.device_id "
        t"WHERE d.citizen_id = {citizen_id} "
        t"ORDER BY m.measured_at DESC LIMIT {MEASUREMENT_LIMIT}"
    )


def get_doses_today(citizen_id: int) -> list[dict]:
    """
    Henter borgerens doser i dag med status.

    Args:
        citizen_id (int): Borgeren.

    Returns:
        list[dict]: Doser med dose_id, medicine, scheduled_at, urgent, dispensed_at
            og status ("Udleveret", "Afventer" eller "Planlagt").
    """
    return _fetch_all(
        t"SELECT d.dose_id, d.medicine, d.scheduled_at, d.urgent, x.dispensed_at, "
        t"CASE WHEN x.dose_id IS NOT NULL THEN 'Udleveret' "
        t"WHEN d.scheduled_at > now() THEN 'Planlagt' "
        t"ELSE 'Afventer' END AS status "
        t"FROM dose d LEFT JOIN dispensing x ON x.dose_id = d.dose_id "
        t"WHERE d.citizen_id = {citizen_id} AND d.scheduled_at::date = current_date "
        t"ORDER BY d.scheduled_at"
    )


def get_alarms(citizen_id: int) -> list[dict]:
    """
    Henter doser, der ikke er udleveret 10 min efter tidspunktet.

    Args:
        citizen_id (int): Borgeren.

    Returns:
        list[dict]: Doser med dose_id, medicine og scheduled_at.
    """
    return _fetch_all(
        t"SELECT m.dose_id, d.medicine, m.scheduled_at "
        t"FROM missed_dispensing m JOIN dose d ON d.dose_id = m.dose_id "
        t"WHERE m.citizen_id = {citizen_id} ORDER BY m.scheduled_at"
    )
