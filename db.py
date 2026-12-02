"""Database helpers for the Cube Timer front end.

Connection settings come from environment variables so no passwords live in
the code. Defaults match your milestone (database ll_pukrainetz on localhost).
"""
import os
from contextlib import contextmanager

import mysql.connector

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", ""),
}


def get_conn():
    return mysql.connector.connect(**CONFIG)


def query(sql, params=None):
    """Run a SELECT and return a list of dict rows. Always pass values via
    params (%s placeholders) -- never build SQL with string formatting."""
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        return cur.fetchall()
    finally:
        conn.close()


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction():
    """Yield a cursor; commit on success, roll back on any error."""
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute(sql, params=None):
    """Run a single INSERT/UPDATE/DELETE. Returns the new row id (if any)."""
    with transaction() as cur:
        cur.execute(sql, params or ())
        return cur.lastrowid


def call_proc(name, args=()):
    """Call a stored procedure and return the rows of its first result set."""
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.callproc(name, args)
        rows = []
        for result in cur.stored_results():
            rows.extend(result.fetchall())
        conn.commit()
        return rows
    finally:
        conn.close()


def _statements(path, separator):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    # drop whole-line comments so comment-only chunks disappear
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("--"))
    for chunk in text.split(separator):
        chunk = chunk.strip()
        if chunk:
            yield chunk


def reset_database():
    """Rebuild every table, reload the sample data, and recreate the trigger
    and stored procedures. Used by the 'Reset demo data' button."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for stmt in _statements(os.path.join(BASE_DIR, "schema.sql"), ";\n"):
            cur.execute(stmt)
        for stmt in _statements(os.path.join(BASE_DIR, "routines.sql"), "\n//\n"):
            cur.execute(stmt)
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()
    finally:
        conn.close()
