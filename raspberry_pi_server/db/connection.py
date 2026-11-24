"""
Database modul til SmartCare+ serveren.
Opretter forbindelsen til PostgreSQL ud fra miljøvariablen DATABASE_URL.
"""

import os

import psycopg
from psycopg.rows import DictRow, dict_row

CONNECT_TIMEOUT = 5


def get_connection() -> psycopg.Connection[DictRow]:
    """
    Opretter en ny forbindelse, der gemmer automatisk og returnerer rækker som dicts.

    Returns:
        psycopg.Connection[DictRow]: Forbindelsen. Bruges med "with", så den lukkes.

    Raises:
        RuntimeError: Hvis DATABASE_URL mangler.
        psycopg.OperationalError: Hvis databasen ikke kan nås.
    """
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL mangler")

    return psycopg.connect(
        url,
        autocommit=True,
        row_factory=dict_row,
        connect_timeout=CONNECT_TIMEOUT,
    )
