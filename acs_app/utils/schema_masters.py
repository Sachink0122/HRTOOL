# acs_app/utils/schema_masters.py
from .paths_db import connect
import os

def _has_column(cur, table, col):
    cur.execute(f"PRAGMA table_info({table})")
    return any(r[1].lower() == col.lower() for r in cur.fetchall())

def _ensure_column(cur, table, col, ddl):
    if not _has_column(cur, table, col):
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")

def ensure_masters_schema():
    """
    Idempotent schema for:
      - clients
      - percentage_slabs
      - commodities
      - questionnaires (file catalog)
    Safe to call every startup.
    """
    con = connect(); cur = con.cursor()

    # Clients
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            mobile TEXT,
            email TEXT,
            address TEXT,
            city TEXT,
            gst TEXT,
            notes TEXT,
            active INTEGER DEFAULT 1
        )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_clients_name ON clients(name)")

    # Percentage slabs
    cur.execute("""
        CREATE TABLE IF NOT EXISTS percentage_slabs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            percent REAL NOT NULL DEFAULT 0,
            notes TEXT,
            active INTEGER DEFAULT 1
        )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_slabs_name ON percentage_slabs(name)")

    # Commodities
    cur.execute("""
        CREATE TABLE IF NOT EXISTS commodities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            active INTEGER DEFAULT 1
        )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_commodities_name ON commodities(name)")

    # Questionnaires (file catalog only; file lives on disk)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS questionnaires (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            original_filename TEXT,
            file_size INTEGER,
            uploaded_on TEXT  -- ISO
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS ix_questionnaires_title ON questionnaires(title)")

    con.commit(); con.close()
