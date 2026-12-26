from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .config import settings

SCHEMA = Path(__file__).resolve().parents[2] / "db" / "schema.sql"


def connect() -> psycopg.Connection:
    return psycopg.connect(settings.database_url, row_factory=dict_row)


def init_db() -> None:
    with connect() as conn:
        conn.execute(SCHEMA.read_text())


if __name__ == "__main__":
    init_db()
    print("Schema ready.")
