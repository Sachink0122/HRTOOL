# acs_app/utils/paths_db.py
import os
import sqlite3
from contextlib import closing

# --------- App paths (DB + storage folders) ----------
APP_DIR    = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR   = os.path.join(APP_DIR, "data")
DOCS_DIR   = os.path.join(APP_DIR, "docs")      # encrypted documents go here
QUESTIONNAIRE_DIR = os.path.join(DOCS_DIR, "questionnaires")
os.makedirs(QUESTIONNAIRE_DIR, exist_ok=True)
PHOTOS_DIR = os.path.join(APP_DIR, "photos")    # profile photos (plain)
DB_PATH    = os.path.join(DATA_DIR, "acs.db")


def _ensure_dirs():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(DOCS_DIR, exist_ok=True)
    os.makedirs(PHOTOS_DIR, exist_ok=True)


def connect():
    """Open a SQLite connection with FK support + row factory."""
    _ensure_dirs()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def ensure_default_admin(hash_password, username="admin", password="admin"):
    """
    Create a default admin user if users table is empty.
    Requires a hash_password callable from security.py.
    """
    with closing(connect()) as conn, conn:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if not cur.fetchone():
            # users table will be created by ensure_db(); just return for now
            return
        cur.execute("SELECT COUNT(*) FROM users")
        if (cur.fetchone()[0] or 0) == 0:
            cur.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, hash_password(password), "admin"),
            )


def ensure_db():
    """Create the database schema if missing (idempotent)."""
    _ensure_dirs()
    with closing(connect()) as conn, conn:
        cur = conn.cursor()

        # --- Users (local auth) ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'admin'
        )
        """)

        # --- Core people table (CV repository) ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT,
            middle_name TEXT,
            last_name TEXT,
            name TEXT,                        -- cached "First Middle Last"
            location TEXT,
            dob TEXT,                         -- ISO: YYYY-MM-DD
            email TEXT,
            mobile TEXT,
            gender TEXT,
            qualification TEXT,
            certificates TEXT,
            discipline TEXT,                  -- Mechanical/Electrical/Civil/...
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cand_name ON candidates(name)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cand_email ON candidates(email)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cand_mobile ON candidates(mobile)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cand_loc ON candidates(location)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cand_disc ON candidates(discipline)")

        # --- Extra attributes (like NDT Expiry) ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS custom_fields (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            field_label TEXT NOT NULL,
            field_value TEXT,
            UNIQUE(candidate_id, field_label),
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
        )
        """)

        # --- Encrypted documents linked to candidate ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            enc_filename TEXT NOT NULL,       -- stored file name (encrypted)
            original_name TEXT,               -- original name shown in UI
            kind TEXT,                        -- CV / Certificate / Offer / Other
            uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
        )
        """)

        # --- Skills master + candidate levels (1..5) ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS candidate_skills (
            candidate_id INTEGER NOT NULL,
            skill_id INTEGER NOT NULL,
            level INTEGER DEFAULT 3 CHECK(level BETWEEN 1 AND 5),
            PRIMARY KEY(candidate_id, skill_id),
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
            FOREIGN KEY(skill_id) REFERENCES skills(id) ON DELETE CASCADE
        )
        """)

        # --- Certifications master + candidate certs ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS certifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS candidate_certs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            cert_id INTEGER NOT NULL,
            cert_no TEXT,
            issued_on TEXT,                   -- ISO date
            expires_on TEXT,                  -- ISO date
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
            FOREIGN KEY(cert_id) REFERENCES certifications(id) ON DELETE CASCADE
        )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_certs_exp ON candidate_certs(expires_on)")

        # --- Projects + assignments (for availability/roster) ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            client TEXT,
            location TEXT,
            start_date TEXT,                  -- ISO date
            end_date TEXT                     -- ISO date
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            role TEXT,
            start_date TEXT,                  -- ISO date
            end_date TEXT,                    -- ISO date (NULL/empty = ongoing)
            allocation INTEGER DEFAULT 100 CHECK(allocation BETWEEN 1 AND 100),
            FOREIGN KEY(candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_asg_date ON assignments(start_date, end_date)")

        # --- (Hooks for future analytics) ---
        # e.g., audit_log, saved_views can be added later

        # Simple trigger to update updated_at on candidate changes
        cur.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_candidates_updated
        AFTER UPDATE ON candidates
        BEGIN
            UPDATE candidates SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
        END;
        """)

# Convenience import surface for other modules
__all__ = [
    "APP_DIR", "DATA_DIR", "DOCS_DIR", "PHOTOS_DIR", "DB_PATH",
    "connect", "ensure_db", "ensure_default_admin",
]
