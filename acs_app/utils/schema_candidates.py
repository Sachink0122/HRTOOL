# acs_app/utils/schema_candidates.py
from .paths_db import connect

def ensure_passout_year_column():
    """
    Idempotently add passout_year to candidates.
    Safe to call every startup; does nothing if column exists.
    """
    con = connect(); cur = con.cursor()
    cur.execute("PRAGMA table_info(candidates)")
    cols = {r[1] for r in cur.fetchall()}
    if "passout_year" not in cols:
        cur.execute("ALTER TABLE candidates ADD COLUMN passout_year INTEGER")
        con.commit()
    con.close()
