import os

import psycopg
from psycopg.rows import DictRow, dict_row

CONNECT_TIMEOUT = 5  # sekunder, så en tråd ikke hænger, hvis databasen er nede


def get_connection() -> psycopg.Connection[DictRow]:
    """Opretter en ny forbindelse, der gemmer automatisk og returnerer rækker som dicts."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL mangler")

    return psycopg.connect(
        url,
        autocommit=True,
        row_factory=dict_row,
        connect_timeout=CONNECT_TIMEOUT,
    )
