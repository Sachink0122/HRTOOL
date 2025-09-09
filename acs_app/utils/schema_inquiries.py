# acs_app/utils/schema_inquiries.py
from .paths_db import connect
from datetime import datetime

def _add_col(cur, table, coldef):
    # idempotent column add
    col = coldef.split()[0]
    cur.execute("PRAGMA table_info(%s)" % table)
    if not any(r[1] == col for r in cur.fetchall()):
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {coldef}")

def ensure_inquiries_schema():
    con = connect(); cur = con.cursor()

    # master table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS inquiries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ref_no TEXT UNIQUE,
        client_id INTEGER,
        pm_name TEXT,
        pm_designation TEXT,
        pm_mobile TEXT,
        pm_email TEXT,
        project_name TEXT,
        project_location TEXT,
        budget REAL,
        project_duration TEXT,
        engineers_needed INTEGER DEFAULT 0,
        qualification_required TEXT,
        experience_required TEXT,
        branch TEXT,
        expertise TEXT,
        hours_per_day REAL,
        days_per_week REAL,
        accommodation TEXT,         -- Yes/No or description
        fooding TEXT,                -- scope/notes
        travelling TEXT,             -- scope/notes
        other_instructions TEXT,
        inquiry_date TEXT,           -- ISO YYYY-MM-DD
        inquiry_time TEXT,           -- HH:MM 24h
        status TEXT DEFAULT 'New',   -- New/Closed/Restructure/Hold
        revision INTEGER DEFAULT 0,
        slab_id INTEGER,
        margin_pct REAL,             -- header default (nullable)
        total_basic REAL DEFAULT 0,
        total_margin_value REAL DEFAULT 0,
        tax_pct REAL DEFAULT 0,
        tax_value REAL DEFAULT 0,
        grand_total REAL DEFAULT 0,
        last_followup TEXT,          -- ISO date of last follow-up
        created_on TEXT,             -- ISO datetime
        updated_on TEXT              -- ISO datetime
    )""")

    # keep additive, just in case table existed before
    _add_col(cur, "inquiries", "travelling TEXT")
    _add_col(cur, "inquiries", "fooding TEXT")
    _add_col(cur, "inquiries", "accommodation TEXT")
    _add_col(cur, "inquiries", "last_followup TEXT")

    # per-person assignments with margin overrides
    cur.execute("""
    CREATE TABLE IF NOT EXISTS inquiry_candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        inquiry_id INTEGER NOT NULL,
        candidate_id INTEGER NOT NULL,
        salary REAL DEFAULT 0,
        margin_pct REAL,             -- if null -> inherit from header slab
        margin_value REAL DEFAULT 0
    )""")

    # optional file attachments (kept simple)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS inquiry_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        inquiry_id INTEGER NOT NULL,
        stored_filename TEXT,
        original_filename TEXT,
        file_size INTEGER,
        uploaded_on TEXT
    )""")

    con.commit(); con.close()

def new_inquiry_ref():
    """INQ-YYYYMMDD-### sequence per day."""
    today = datetime.today().strftime("%Y%m%d")
    con = connect(); cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM inquiries WHERE ref_no LIKE ?", (f"INQ-{today}-%",))
    n = (cur.fetchone() or [0])[0] + 1
    con.close()
    return f"INQ-{today}-{n:03d}"
