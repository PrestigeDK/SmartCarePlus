""" Regex validering af beskeder og alle INSERT/SELECT forsprøgelser

Validering: alle beskeder kontrolleres før de gemmes, så ugyldige eller manipulerede data aldrig når ind i databasen
Forspørgelser: skrives som t-strings. psycopg sender værdierne som parametre, aldrig som tekst, så databasen er beskyttet mod SQL injection
"""

import re
from string.templatelib import Template

from db.connection import get_connection

"""Validering, målinger fra armbåndet"""

MAALING = re.compile(
    r"^ID:(?P<enhed_id>\d{1,4});HR:(?P<puls>\d{2,3});"
    r"TEMP:(?P<temperatur>\d{2}\.\d);BAT:(?P<batteri>\d{1,3})$"

""" RFID scanning fra pilleboksen, den negative lookahead (?!....) afviser "00 00 00 00, som RC522 sender ved fejlbesked"""
RFID = re.compile(r"^RFID:(?!00(?: 00){3}$)(?P<uid>[0-9A-F]{2}(?: [0-9A-F]{2}){3})$")

""" Kvittering fra pilleboksen, når en dosis er udleveret"""
KVITTERING = re.compile(r"^UDLEVERET:(?P<dosis_id>\d+)$")

PULS_MIN, PULS_MAX = 20, 250
TEMP_MIN, TEMP_MAX = 20.0, 45.0

def valider_maaling(message: str) -> dict | None:
    """Returnerer målingen som en dict, eller None hvis beskeden er ugyldig."""
    match = MAALING.fullmatch(message)
    if match is None:
        return None

    puls = int(match["puls"])
    temperatur = float(match["temperatur"])
    batteri = int(match["batteri"])
    if not (PULS_MIN <= puls <= PULS_MAX and TEMP_MIN <= temperatur <= TEMP_MAX and batteri <= 100):
        return None

    return {"enhed_id": int(match["enhed_id"]), "puls": puls, "temperatur"

def valider_rfid(message: str) -> str | None:
    """Returnerer brikkens UID, eller None hvis beskeden er ugyldig."""
    match = RFID.fullmatch(message)
    return match["uid"] if match else None


def valider_kvittering(message: str) -> int | None:
    """Returnerer dosis_id fra en kvittering, eller None hvis beskeden er ugyldig."""
    match = KVITTERING.fullmatch(message)
    return int(match["dosis_id"]) if match else None
 
"""Åbner en forbindelse og lukker forbindelsen igen, kører kun en SQL sætning ad gangen"""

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
    """Gemmer en valideret måling fra armbåndet."""
    _execute(
        t"INSERT INTO maaling (enhed_id, puls, hudtemperatur, batteri) "
        t"VALUES ({maaling['enhed_id']}, {maaling['puls']}, {maaling['temperatur']}, {maaling['batteri']})"
    )


def gem_rfid_scanning(enhed_id: int, uid: str, medarbejder_id: int | None) -> None:
    """Logger et adgangsforsøg på pilleboksen, også afviste."""
    godkendt = medarbejder_id is not None
    _execute(
        t"INSERT INTO rfid_scanning (medarbejder_id, enhed_id, uid, godkendt) "
        t"VALUES ({medarbejder_id}, {enhed_id}, {uid}, {godkendt})"
    )


def registrer_udlevering(dosis_id: int, godkendt_af: int | None = None) -> None:
    """Kalder den stored procedure, som afviser ukendte, for tidlige, dobbelte
    og ikke godkendte akutte doser med en psycopg.Error."""
    _execute(t"CALL registrer_udlevering({dosis_id}, {godkendt_af})")


"""Henter data"""

def find_medarbejder_ved_rfid(uid: str) -> int | None:
    """Returnerer medarbejder_id for sundhedspersonale med denne brik, ellers None."""
    row = _fetch_one(
        t"SELECT medarbejder_id FROM medarbejder "
        t"WHERE rfid_uid = {uid} AND rolle = 'sundhedspersonale'"
    )
    return row["medarbejder_id"] if row else None


def hent_armbaand(borger_id: int) -> int | None:
    """Returnerer enhed_id for borgerens armbånd, så en påmindelse kan sendes."""
    row = _fetch_one(t"SELECT enhed_id FROM enhed WHERE borger_id = {borger_id} AND type = 'armbaand'")
    return row["enhed_id"] if row else None


def hent_forfaldne_doser() -> list[dict]:
    """Planlagte doser, hvis tidspunkt er nået inden for 10 minutter, og som ikke er udleveret.
    Efter 10 minutter bliver de i stedet til en alarm."""
    return _fetch_all(
        t"SELECT d.dosis_id, d.borger_id FROM dosis d "
        t"LEFT JOIN udlevering u ON u.dosis_id = d.dosis_id "
        t"WHERE u.dosis_id IS NULL AND NOT d.akut "
        t"AND d.medicintidspunkt BETWEEN now() - INTERVAL '10 minutes' AND now()"
    )


def hent_akutte_doser() -> list[dict]:
    """Akutte doser, der venter på godkendelse fra sundhedspersonale."""
    return _fetch_all(
        t"SELECT d.dosis_id, d.borger_id FROM dosis d "
        t"LEFT JOIN udlevering u ON u.dosis_id = d.dosis_id "
        t"WHERE d.akut AND u.dosis_id IS NULL ORDER BY d.dosis_id"
    )


def hent_maalinger(minutes: int = 10) -> list[dict]:
    """Målinger fra de seneste minutter til dashboardets."""
    return _fetch_all(
        t"SELECT e.borger_id, to_char(m.tidspunkt, 'HH24:MI:SS') AS tid, m.puls, "
        t"m.hudtemperatur::float AS hudtemperatur, m.batteri FROM maaling m "
        t"JOIN enhed e ON e.enhed_id = m.enhed_id "
        t"WHERE m.tidspunkt > now() - make_interval(mins => {minutes}) ORDER BY m.tidspunkt"
    )


def hent_udleveringer() -> list[dict]:
    """De seneste 20 udleveringer og hvem der evt. godkendte dem."""
    return _fetch_all(
        t"SELECT u.dosis_id, to_char(u.tidspunkt, 'DD-MM HH24:MI') AS tid, d.akut, "
        t"m.navn AS godkendt_af FROM udlevering u "
        t"JOIN dosis d ON d.dosis_id = u.dosis_id "
        t"LEFT JOIN medarbejder m ON m.medarbejder_id = u.godkendt_af "
        t"ORDER BY u.tidspunkt DESC LIMIT 20"
    )


def hent_alarmer() -> list[dict]:
    """Doser, der ikke er udleveret 10 minutter efter medicintidspunktet."""
    return _fetch_all(
        t"SELECT dosis_id, borger_id, to_char(medicintidspunkt, 'DD-MM HH24:MI') AS tid "
        t"FROM manglende_udlevering ORDER BY medicintidspunkt"
    )
