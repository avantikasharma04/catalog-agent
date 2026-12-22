import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog.db import DatabaseError, connect, create_tables, table_names


def explain(error):
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url.startswith(("postgresql://", "postgres://")):
        return "DATABASE_URL must start with postgresql:// (remove anything before it, such as psql)"
    try:
        parts = urlsplit(url)
        host, user, password, database = parts.hostname, parts.username, parts.password, parts.path.strip("/")
    except ValueError:
        return "DATABASE_URL is not a valid address"
    if not password:
        return "DATABASE_URL has no password in it"
    if "*" in password or "\u2022" in password:
        return "The password was copied while hidden. Click Show password in Neon, then copy again"
    if not host or "." not in host:
        return "DATABASE_URL has no full host name, so part of it is missing"
    if not user or not database:
        return "DATABASE_URL is cut off: the user or database name is missing"
    message = " ".join(str(error).split()).replace(url, "[url]").replace(password, "[password]")
    return f"DATABASE_URL looks complete, but the connection failed: {message[:400]}"


def main():
    load_dotenv(ROOT / ".env")
    try:
        with connect() as conn:
            create_tables(conn)
            print("Tables:", ", ".join(table_names(conn)))
    except DatabaseError as error:
        sys.exit(f"FAILED: {error}")
    except psycopg.Error as error:
        sys.exit(f"FAILED: {explain(error)}")


if __name__ == "__main__":
    main()
