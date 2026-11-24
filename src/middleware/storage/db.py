"""Database access shared by all modules.

The original code opened one global MySQL connection per module and used it
from several threads, which mysql.connector does not support. Here every
thread gets its own connection, and the schema is created on first use.

SQL is written with MySQL's "%s" placeholders; for the SQLite backend they
are translated to "?".
"""
import datetime
import os
import re
import sqlite3
import threading

from middleware import config


_local = threading.local()
_schema_lock = threading.Lock()
_schema_ready = False

sqlite3.register_adapter(datetime.datetime, lambda d: d.isoformat(" ", "seconds"))

_SCHEMA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


def _schema_statements():
    with open(_SCHEMA_FILE) as f:
        text = "\n".join(l for l in f if not l.strip().startswith("--"))
    for stmt in text.split(";"):
        stmt = stmt.strip()
        if not stmt or re.match(r"(?i)(create\s+database|use)\b", stmt):
            continue
        yield stmt


def _connect():
    if config.DB_BACKEND == "sqlite":
        conn = sqlite3.connect(config.SQLITE_PATH, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn
    import mysql.connector  # imported lazily so SQLite works without it
    try:
        return mysql.connector.connect(host=config.DB_HOST, user=config.DB_USER,
                                       password=config.DB_PASSWORD, database=config.DB_NAME)
    except mysql.connector.errors.ProgrammingError:
        # Database does not exist yet: create it.
        conn = mysql.connector.connect(host=config.DB_HOST, user=config.DB_USER,
                                       password=config.DB_PASSWORD)
        conn.cursor().execute("CREATE DATABASE IF NOT EXISTS `%s`" % config.DB_NAME)
        conn.database = config.DB_NAME
        return conn


def get_connection():
    global _schema_ready
    conn = getattr(_local, "conn", None)
    if conn is None:
        conn = _connect()
        _local.conn = conn
    if not _schema_ready:
        with _schema_lock:
            if not _schema_ready:
                cur = conn.cursor()
                for stmt in _schema_statements():
                    cur.execute(stmt)
                conn.commit()
                _schema_ready = True
    return conn


def execute(sql, params=(), fetch=None):
    """Run one statement and commit.

    fetch: None -> return nothing, "one" -> one row, "all" -> list of rows.
    """
    conn = get_connection()
    if config.DB_BACKEND == "sqlite":
        sql = sql.replace("%s", "?")
    cur = conn.cursor()
    cur.execute(sql, tuple(params))
    rows = None
    if fetch == "one":
        rows = cur.fetchone()
    elif fetch == "all":
        rows = cur.fetchall()
    conn.commit()
    cur.close()
    return rows


def now():
    return datetime.datetime.now().replace(microsecond=0)
