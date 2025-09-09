# acs_app/utils/schema_projects.py
from .paths_db import connect

def _has_column(cur, table, col):
    cur.execute(f"PRAGMA table_info({table})")
    return any(r[1].lower() == col.lower() for r in cur.fetchall())

def _ensure_column(cur, table, col, ddl):
    if not _has_column(cur, table, col):
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")

def ensure_projects_schema():
    """
    Idempotent schema + migrations for projects/assignments.
    Safe to call every startup.
    """
    conn = connect(); cur = conn.cursor()

    # --- projects (create minimal, then add columns safely) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)
    _ensure_column(cur, "projects", "client",     "client TEXT")
    _ensure_column(cur, "projects", "location",   "location TEXT")
    _ensure_column(cur, "projects", "start_date", "start_date TEXT")  # ISO YYYY-MM-DD
    _ensure_column(cur, "projects", "end_date",   "end_date TEXT")
    _ensure_column(cur, "projects", "status",     "status TEXT DEFAULT 'Active'")
    _ensure_column(cur, "projects", "notes",      "notes TEXT")

    # --- assignments (create if missing, then add columns safely) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            project_id   INTEGER NOT NULL,
            start_date TEXT NOT NULL,
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
            FOREIGN KEY(project_id)   REFERENCES projects(id)   ON DELETE CASCADE
        )
    """)
    _ensure_column(cur, "assignments", "role",           "role TEXT")
    _ensure_column(cur, "assignments", "end_date",       "end_date TEXT")
    _ensure_column(cur, "assignments", "allocation_pct", "allocation_pct INTEGER DEFAULT 100")
    _ensure_column(cur, "assignments", "notes",          "notes TEXT")

    cur.execute("CREATE INDEX IF NOT EXISTS idx_asg_cand ON assignments(candidate_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_asg_proj ON assignments(project_id)")

    # allow upserts on custom_fields (used for NDT/Bench)
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_custom_fields_cid_label
        ON custom_fields(candidate_id, field_label)
    """)

    conn.commit(); conn.close()
