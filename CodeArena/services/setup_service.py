"""Idempotent local schema bootstrap; it never drops data or tables."""
from pathlib import Path
import mysql.connector


def initialize_database(config):
    conn = mysql.connector.connect(host=config["DB_HOST"], port=config["DB_PORT"], user=config["DB_USER"], password=config["DB_PASSWORD"], autocommit=True)
    try:
        cur = conn.cursor()
        sql = (Path(__file__).resolve().parents[1] / "sql" / "database.sql").read_text(encoding="utf-8")
        for statement in sql.split(";"):
            statement = statement.strip()
            if statement:
                cur.execute(statement)
        cur.close()
    finally:
        conn.close()

