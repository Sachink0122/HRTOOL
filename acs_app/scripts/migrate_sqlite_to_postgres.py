"""One-time helper to migrate from an existing SQLite DB to this Postgres schema.

Usage:
  python -m app.scripts.migrate_sqlite_to_postgres --sqlite /path/to/old.db
Make sure API is using the Postgres database (DATABASE_URL or POSTGRES_*).

This is a minimal scaffold; extend field mappings as per your legacy schema.
"""
import argparse, sqlite3
from sqlalchemy.orm import Session
from app.db import SessionLocal, Base, engine
from app import models

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sqlite', required=True)
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    src = sqlite3.connect(args.sqlite)
    db: Session = SessionLocal()
    try:
        # Example: migrate candidates (adjust column names to match your old DB)
        cur = src.cursor()
        cur.execute('SELECT id, name, email, phone, location FROM candidates')
        rows = cur.fetchall()
        for r in rows:
            _, name, email, phone, location = r
            c = models.Candidate(name=name or '', email=email, phone=phone, location=location)
            db.add(c)
        db.commit()
        print(f'Migrated {len(rows)} candidates. Extend script for documents, masters, and flows.')
    finally:
        db.close(); src.close()

if __name__ == '__main__':
    main()
