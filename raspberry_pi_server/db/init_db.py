"""Opretter databasen ud fra schema.sql. 
Første gang skal filen køres som databasens ejer (postgres) raspberry_pi_server:
    DATABASE_URL=postgresql://postgres@localhost/smartcare python -m db.init_db
"""


from pathlib import Path

import psycopg

from db.connection import get_connection

SCHEMA = Path (__file__).with_name("schema.sql")


def init_db() -> None:
    """Kører hele schema.sql så alt oprettes, eller intet oprettes"""
    with get_connection() as conn, conn.transaction():
        conn.execute(SCHEMA.read_text(encoding="uft-8"))


if __name__ == "main":
    try:
        init_db()
    except psycopg.Error as error:
        raise SystemExit (f"Databasen blev ikke oprettet": {error}")
    print ("Databasen er oprettet") 
    