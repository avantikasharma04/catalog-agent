import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql")


class DatabaseError(Exception):
    pass


def connect():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise DatabaseError("Missing in .env: DATABASE_URL")
    return psycopg.connect(url, row_factory=dict_row, connect_timeout=20)


def create_tables(conn):
    conn.execute(SCHEMA.read_text())
    conn.commit()


def table_names(conn):
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' ORDER BY table_name"
    )
    return [row["table_name"] for row in rows]
