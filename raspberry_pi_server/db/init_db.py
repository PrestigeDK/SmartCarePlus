"""
Opretter SmartCare+ databasen ud fra schema.sql.

Køres en gang som databasens ejer fra mappen raspberry_pi_server:
    DATABASE_URL=postgresql://postgres@localhost/smartcare python -m db.init_db
"""

from pathlib import Path

import psycopg

from db.connection import get_connection

SCHEMA = Path(__file__).with_name("schema.sql")


def init_db() -> None:
    """
    Kører hele schema.sql som én transaktion: alt oprettes, eller intet gør.

    Raises:
        psycopg.Error: Hvis en af sætningerne i schema.sql fejler.
    """
    with get_connection() as conn, conn.transaction():
        conn.execute(SCHEMA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    try:
        init_db()
    except psycopg.Error as error:
        raise SystemExit(f"Databasen blev ikke oprettet: {error}")
    print("Databasen er oprettet")
