import json
import os

from . import config


def connect():
    import psycopg
    from psycopg.rows import dict_row
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL belum diisi di .env")
    return psycopg.connect(url, row_factory=dict_row, connect_timeout=20, prepare_threshold=None)


def log_event(conn, kind, **detail):
    conn.execute("insert into events (kind, detail) values (%s, %s)", (kind, json.dumps(detail, default=str)))
    conn.commit()


def migrate(conn):
    sql = (config.ROOT / "supabase" / "schema.sql").read_text(encoding="utf-8")
    conn.execute(sql)
    conn.commit()
