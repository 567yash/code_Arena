"""Idempotent local schema bootstrap; it never drops data or tables."""
from pathlib import Path
import mysql.connector
from mysql.connector import errors as mysql_errors


def _ensure_user_preferences(cur):
    """Create user_preferences when missing and add default_avatar when absent."""
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_preferences (
         user_id BIGINT UNSIGNED PRIMARY KEY, editor_font_size TINYINT UNSIGNED NOT NULL DEFAULT 16,
         sound_enabled BOOLEAN NOT NULL DEFAULT TRUE, notifications_enabled BOOLEAN NOT NULL DEFAULT TRUE,
         default_avatar VARCHAR(32) NOT NULL DEFAULT 'fox',
         updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
         CONSTRAINT fk_preferences_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
    """)
    try:
        cur.execute(
            "ALTER TABLE user_preferences ADD COLUMN default_avatar VARCHAR(32) NOT NULL DEFAULT 'fox' AFTER notifications_enabled"
        )
    except mysql_errors.ProgrammingError as exc:
        if getattr(exc, "errno", None) != 1060:
            raise


def initialize_database(config):
    conn = mysql.connector.connect(host=config["DB_HOST"], port=config["DB_PORT"], user=config["DB_USER"], password=config["DB_PASSWORD"], autocommit=True)
    try:
        cur = conn.cursor()
        sql = (Path(__file__).resolve().parents[1] / "sql" / "database.sql").read_text(encoding="utf-8")
        for statement in sql.split(";"):
            statement = statement.strip()
            if statement:
                cur.execute(statement)
        _ensure_user_preferences(cur)
        cur.close()
    finally:
        conn.close()
