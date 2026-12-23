import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")


class DatabaseError(Exception):
    pass


def database_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise DatabaseError("Missing in .env: DATABASE_URL")
    return url


def connect():
    return psycopg.connect(database_url(), row_factory=dict_row, connect_timeout=20)


def open_pool():
    return ConnectionPool(
        database_url(), min_size=1, max_size=4, open=True, check=ConnectionPool.check_connection,
        kwargs={"row_factory": dict_row, "connect_timeout": 20},
    )


def create_tables(conn):
    conn.execute(SCHEMA.read_text())
    conn.commit()


def table_names(conn):
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' ORDER BY table_name"
    )
    return [row["table_name"] for row in rows]


def save_supplier(conn, supplier_id, name):
    conn.execute(
        "INSERT INTO suppliers (id, name) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name",
        (supplier_id, name),
    )


def find_mapping(conn, supplier_id, columns):
    return conn.execute(
        "SELECT * FROM mappings WHERE supplier_id = %s AND source_columns = %s",
        (supplier_id, Jsonb(columns)),
    ).fetchone()


def latest_mapping(conn, supplier_id):
    return conn.execute(
        "SELECT * FROM mappings WHERE supplier_id = %s ORDER BY version DESC LIMIT 1", (supplier_id,)
    ).fetchone()


def save_mapping(conn, supplier_id, columns, mapping):
    previous = latest_mapping(conn, supplier_id)
    version = previous["version"] + 1 if previous else 1
    conn.execute(
        "INSERT INTO mappings (supplier_id, version, source_columns, mapping) VALUES (%s, %s, %s, %s)",
        (supplier_id, version, Jsonb(columns), Jsonb(mapping)),
    )
    return version


def approve_mapping(conn, supplier_id, version):
    row = conn.execute(
        "UPDATE mappings SET status = 'approved', approved_at = now() "
        "WHERE supplier_id = %s AND version = %s RETURNING id",
        (supplier_id, version),
    ).fetchone()
    return row is not None


def save_trace(conn, step, detail, file_id=None, supplier_sku=None, seconds=None, cost_usd=None):
    conn.execute(
        "INSERT INTO traces (file_id, supplier_sku, step, detail, seconds, cost_usd) VALUES (%s, %s, %s, %s, %s, %s)",
        (file_id, supplier_sku, step, Jsonb(detail), seconds, cost_usd),
    )


def drop_unapproved_mappings(conn):
    return conn.execute("DELETE FROM mappings WHERE status = 'proposed'").rowcount


def find_file(conn, supplier_id, sha256):
    return conn.execute(
        "SELECT * FROM files WHERE supplier_id = %s AND sha256 = %s", (supplier_id, sha256)
    ).fetchone()


def save_file(conn, supplier_id, filename, sha256):
    return conn.execute(
        "INSERT INTO files (supplier_id, filename, sha256) VALUES (%s, %s, %s) RETURNING id",
        (supplier_id, filename, sha256),
    ).fetchone()["id"]


def save_product(conn, supplier_id, sku, file_id, data, raw=None):
    conn.execute(
        "INSERT INTO products (supplier_id, supplier_sku, file_id, data, raw, status) VALUES (%s, %s, %s, %s, %s, 'ready') "
        "ON CONFLICT (supplier_id, supplier_sku) DO UPDATE "
        "SET file_id = EXCLUDED.file_id, data = products.data || jsonb_strip_nulls(EXCLUDED.data), raw = EXCLUDED.raw, status = 'ready', updated_at = now()",
        (supplier_id, sku, file_id, Jsonb(data), Jsonb(raw)),
    )


def save_review_item(conn, supplier_id, sku, file_id, raw, data, problems, suggestions=()):
    conn.execute(
        "INSERT INTO review_items (supplier_id, supplier_sku, file_id, raw, data, problems, suggestions) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (supplier_id, sku, file_id, Jsonb(raw), Jsonb(data), Jsonb(problems), Jsonb(list(suggestions))),
    )


def known_products(conn, supplier_id):
    rows = conn.execute(
        "SELECT data FROM products WHERE supplier_id = %s ORDER BY supplier_sku", (supplier_id,)
    )
    return [row["data"] for row in rows]


def known_rows(conn, supplier_id):
    rows = conn.execute(
        "SELECT supplier_sku, raw FROM products WHERE supplier_id = %s AND raw IS NOT NULL "
        "UNION ALL SELECT supplier_sku, raw FROM review_items WHERE supplier_id = %s AND status <> 'superseded'",
        (supplier_id, supplier_id),
    )
    known = {}
    for row in rows:
        known.setdefault(row["supplier_sku"], []).append(row["raw"])
    return known


def replace_open_items(conn, supplier_id, sku):
    conn.execute(
        "UPDATE review_items SET status = 'superseded', resolved_at = now() "
        "WHERE supplier_id = %s AND supplier_sku = %s AND status = 'open'",
        (supplier_id, sku),
    )


def is_held(conn, supplier_id, sku):
    return conn.execute(
        "SELECT 1 FROM review_items WHERE supplier_id = %s AND supplier_sku = %s AND status = 'open' LIMIT 1",
        (supplier_id, sku),
    ).fetchone() is not None


def clear_results(conn):
    conn.execute("DELETE FROM traces WHERE step = 'product'")
    conn.execute("DELETE FROM review_items")
    conn.execute("DELETE FROM products")
    conn.execute("DELETE FROM files")


def products_to_push(conn, statuses, limit=None):
    return conn.execute(
        "SELECT p.*, s.name AS supplier_name FROM products p JOIN suppliers s ON s.id = p.supplier_id "
        "WHERE p.status = ANY(%s) AND NOT EXISTS (SELECT 1 FROM review_items r WHERE r.supplier_id = p.supplier_id "
        "AND r.supplier_sku = p.supplier_sku AND r.status = 'open') ORDER BY p.supplier_id, p.id LIMIT %s",
        (list(statuses), limit),
    ).fetchall()


def mark_drafted(conn, product_id, shopify_id):
    conn.execute(
        "UPDATE products SET status = 'drafted', shopify_id = %s, updated_at = now() WHERE id = %s",
        (shopify_id, product_id),
    )


def approved_mappings(conn):
    rows = conn.execute("SELECT supplier_id, source_columns, mapping FROM mappings WHERE status = 'approved'")
    return {(row["supplier_id"], tuple(row["source_columns"])): row["mapping"] for row in rows}


def open_review_items(conn):
    return conn.execute(
        "SELECT r.*, s.name AS supplier_name, f.filename FROM review_items r "
        "JOIN suppliers s ON s.id = r.supplier_id LEFT JOIN files f ON f.id = r.file_id "
        "WHERE r.status = 'open' ORDER BY r.supplier_id, r.id"
    ).fetchall()


def lock_review_item(conn, item_id):
    return conn.execute(
        "SELECT * FROM review_items WHERE id = %s AND status = 'open' FOR UPDATE", (item_id,)
    ).fetchone()


def close_review_item(conn, item_id, status):
    conn.execute("UPDATE review_items SET status = %s, resolved_at = now() WHERE id = %s", (status, item_id))


def find_product(conn, supplier_id, sku):
    return conn.execute(
        "SELECT * FROM products WHERE supplier_id = %s AND supplier_sku = %s", (supplier_id, sku)
    ).fetchone()


def products_in_store(conn):
    return conn.execute(
        "SELECT p.*, s.name AS supplier_name FROM products p JOIN suppliers s ON s.id = p.supplier_id "
        "WHERE p.status IN ('drafted', 'published') ORDER BY p.supplier_id, p.id"
    ).fetchall()


def known_skus(conn):
    rows = conn.execute("SELECT supplier_id, supplier_sku FROM products")
    return [(row["supplier_id"], row["supplier_sku"]) for row in rows]


def update_product_data(conn, product_id, data):
    conn.execute("UPDATE products SET data = %s, updated_at = now() WHERE id = %s", (Jsonb(data), product_id))


def lock_product(conn, product_id):
    return conn.execute(
        "SELECT p.*, s.name AS supplier_name FROM products p JOIN suppliers s ON s.id = p.supplier_id "
        "WHERE p.id = %s FOR UPDATE OF p", (product_id,)
    ).fetchone()


def mark_published(conn, product_id):
    conn.execute("UPDATE products SET status = 'published', updated_at = now() WHERE id = %s", (product_id,))
