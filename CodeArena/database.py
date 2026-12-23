"""Small MySQL access layer. Connections are short lived and all values use parameters."""
from contextlib import contextmanager
from flask import current_app
import mysql.connector
from mysql.connector import pooling

_pool = None


def _connection_pool():
    global _pool
    if _pool is None:
        c = current_app.config
        if not c.get("DB_USER"):
            raise RuntimeError("Database credentials are not configured. Copy .env.example to .env and set DB_USER/DB_PASSWORD.")
        _pool = pooling.MySQLConnectionPool(
            pool_name="codearena_pool", pool_size=8, pool_reset_session=True,
            host=c["DB_HOST"], port=c["DB_PORT"], user=c["DB_USER"],
            password=c["DB_PASSWORD"], database=c["DB_NAME"], charset="utf8mb4",
            collation="utf8mb4_0900_ai_ci", autocommit=False,
        )
    return _pool


@contextmanager
def connection(commit=False):
    conn = _connection_pool().get_connection()
    try:
        yield conn
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(sql, params=()):
    with connection() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close()


def fetch_one(sql, params=()):
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    with connection(commit=True) as conn:
        cur = conn.cursor()
        try:
            cur.execute(sql, params)
            return cur.lastrowid, cur.rowcount
        finally:
            cur.close()


def transaction():
    return connection(commit=True)


def reset_pool():
    global _pool
    _pool = None

