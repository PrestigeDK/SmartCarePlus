from pathlib import Path
import psycopg
from db.connection import get_connection

SCHEMA = Path (__file__).with_name("schema.sql")

def init_db() -> None:
    with get_connection() as conn, conn.transaction():
        conn.execute(SCHEMA.read_text(encoding="uft-8"))

if __name__ == "main":
    try:
        init_db()
    except psycopg.Error as error:
        raise SystemExit (f"Databasen blev ikke oprettet": {error}")
    print ("Databasen er oprettet") 
    