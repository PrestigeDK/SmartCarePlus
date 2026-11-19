"""Validering af beskeder og alle forespørgsler til databasen.

Alle beskeder tjekkes med regex, før de gemmes. SQL skrives som t-strings,
så psycopg sender værdierne som parametre og ikke som tekst (beskytter mod SQL injection).
"""

import re
from string.templatelib import Template

from db.connection import get_connection


MAALING = re.compile(
    r"^ID:(?P<enhed_id>\d{1,4});HR:(?P<puls>\d{2,3});"
    r"TEMP:(?P<hudtemperatur>\d{2}\.\d);BAT:(?P<batteri>\d{1,3})$"
)

# (?!...) afviser "00 00 00 00", som RC522 sender ved fejllæsning
RFID = re.compile(r"^RFID:(?!00(?: 00){3}$)(?P<uid>[0-9A-F]{2}(?: [0-9A-F]{2}){3})$")


KVITTERING = re.compile(r"^UDLEVERET:(?P<dosis_id>\d+)$")

PULS_MIN, PULS_MAX = 20, 250
TEMP_MIN, TEMP_MAX = 20.0, 45.0


def valider_maaling(message: str) -> dict | None:
    """Returnerer målingen som dict, eller None hvis den er ugyldig."""
    match = MAALING.fullmatch(message)
    if match is None:
        return None

    puls = int(match["puls"])
    hudtemperatur = float(match["hudtemperatur"])
    batteri = int(match["batteri"])
    if not (PULS_MIN <= puls <= PULS_MAX and TEMP_MIN <= hudtemperatur <= TEMP_MAX and batteri <= 100):
        return None

    return {"enhed_id": int(match["enhed_id"]), "puls": puls, "hudtemperatur": hudtemperatur, "batteri": batteri}


def valider_rfid(message: str) -> str | None:
    """Returnerer brikkens UID, eller None hvis beskeden er ugyldig."""
    match = RFID.fullmatch(message)
    return match["uid"] if match else None


def valider_kvittering(message: str) -> int | None:
    """Returnerer dosis_id, eller None hvis beskeden er ugyldig."""
    match = KVITTERING.fullmatch(message)
    return int(match["dosis_id"]) if match else None


# Hver funktion åbner en forbindelse, kører én og lukker igen

def _execute(query: Template) -> None:
    with get_connection() as conn:
        conn.execute(query)


def _fetch_one(query: Template) -> dict | None:
    with get_connection() as conn:
        return conn.execute(query).fetchone()


def _fetch_all(query: Template) -> list[dict]:
    with get_connection() as conn:
        return conn.execute(query).fetchall()


def gem_maaling(maaling: dict) -> None:
    _execute(
        t"INSERT INTO maaling (enhed_id, puls, hudtemperatur, batteri) "
        t"VALUES ({maaling['enhed_id']}, {maaling['puls']}, {maaling['hudtemperatur']}, {maaling['batteri']})"
    )


def gem_rfid_scanning(enhed_id: int, uid: str, medarbejder_id: int | None) -> None:
    """Gemmer alle scanninger, også de afviste """
    godkendt = medarbejder_id is not None
    _execute(
        t"INSERT INTO rfid_scanning (medarbejder_id, enhed_id, uid, godkendt) "
        t"VALUES ({medarbejder_id}, {enhed_id}, {uid}, {godkendt})"
    )


def registrer_udlevering(dosis_id: int, godkendt_af: int | None = None) -> None:
    """Databasen afviser ukendte, for tidlige, dobbelte og ikke godkendte akutte doser."""
    _execute(t"CALL registrer_udlevering({dosis_id}, {godkendt_af})")


def find_medarbejder(brugernavn: str) -> dict | None:
    """Bruges ved login"""
    return _fetch_one(
        t"SELECT medarbejder_id, navn, rolle, adgangskode_hash FROM medarbejder "
        t"WHERE brugernavn = {brugernavn}"
    )


def find_medarbejder_ved_rfid(uid: str) -> int | None:
    """Kun sundhedspersonale kan åbne pilleboksen."""
    row = _fetch_one(
        t"SELECT medarbejder_id FROM medarbejder "
        t"WHERE rfid_uid = {uid} AND rolle = 'sundhedspersonale'"
    )
    return row["medarbejder_id"] if row else None


def hent_armbaand(borger_id: int) -> int | None:
    row = _fetch_one(t"SELECT enhed_id FROM enhed WHERE borger_id = {borger_id} AND type = 'armbaand'")
    return row["enhed_id"] if row else None


def hent_forfaldne_doser() -> list[dict]:
    """Doser hvis tidspunkt er nået inden for de sidste 10 min. Derefter bliver de en alarm."""
    return _fetch_all(
        t"SELECT d.dosis_id, d.borger_id FROM dosis d "
        t"LEFT JOIN udlevering u ON u.dosis_id = d.dosis_id "
        t"WHERE u.dosis_id IS NULL AND NOT d.akut "
        t"AND d.medicintidspunkt BETWEEN now() - INTERVAL '10 minutes' AND now()"
    )


def hent_borgere() -> list[dict]:
    return _fetch_all(t"SELECT borger_id, navn FROM borger ORDER BY navn")


def hent_maalinger(borger_id: int, minutes: int = 10) -> list[dict]:
    return _fetch_all(
        t"SELECT to_char(m.tidspunkt, 'HH24:MI:SS') AS tid, m.puls, "
        t"m.hudtemperatur::float AS hudtemperatur, m.batteri FROM maaling m "
        t"JOIN enhed e ON e.enhed_id = m.enhed_id "
        t"WHERE e.borger_id = {borger_id} "
        t"AND m.tidspunkt > now() - make_interval(mins => {minutes}) ORDER BY m.tidspunkt"
    )


def hent_doser_i_dag(borger_id: int) -> list[dict]:
    return _fetch_all(
        t"SELECT d.dosis_id, to_char(d.medicintidspunkt, 'HH24:MI') AS tid, d.medicin, d.akut, "
        t"CASE WHEN u.dosis_id IS NOT NULL THEN 'Udleveret' "
        t"     WHEN d.akut THEN 'Afventer godkendelse' "
        t"     WHEN d.medicintidspunkt > now() THEN 'Planlagt' "
        t"     ELSE 'Afventer' END AS status "
        t"FROM dosis d LEFT JOIN udlevering u ON u.dosis_id = d.dosis_id "
        t"WHERE d.borger_id = {borger_id} AND d.medicintidspunkt::date = current_date "
        t"ORDER BY d.medicintidspunkt"
    )


def hent_alarmer(borger_id: int) -> list[dict]:
    return _fetch_all(
        t"SELECT a.dosis_id, d.medicin, to_char(a.medicintidspunkt, 'HH24:MI') AS tid "
        t"FROM manglende_udlevering a JOIN dosis d ON d.dosis_id = a.dosis_id "
        t"WHERE a.borger_id = {borger_id} ORDER BY a.medicintidspunkt"
    )