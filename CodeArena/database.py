"""Small MySQL access layer. Connections are short lived and all values use parameters."""
from contextlib import contextmanager
import threading
from flask import current_app
import mysql.connector
from mysql.connector import pooling

_pool = None
_pool_lock = threading.Lock()


def _connection_pool():
    """Lazily initialize and return the shared MySQL connection pool.

    Uses double-checked locking so concurrent threaded SocketIO requests
    never race to create duplicate pools with the same pool_name.
    """
    global _pool
    if _pool is None:
        with _pool_lock:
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
    """Execute a parameterized SELECT query and return only the first row (or None)."""
    with connection() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
            return cur.fetchone()
        finally:
            cur.close()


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
    """Clear the cached pool reference (thread-safe); used when config changes."""
    global _pool
    with _pool_lock:
        _pool = None

