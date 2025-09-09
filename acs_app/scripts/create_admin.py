import argparse
from sqlalchemy.orm import Session
from app.db import SessionLocal, Base, engine
from app import models
from app.security import hash_password

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--email', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--password', required=True)
    parser.add_argument('--role', default='Admin')
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        if db.query(models.User).filter(models.User.email==args.email).first():
            print('User already exists.')
            return
        u = models.User(email=args.email, name=args.name, role=args.role, password_hash=hash_password(args.password))
        db.add(u); db.commit()
        print('Admin created:', u.email)
    finally:
        db.close()

if __name__ == '__main__':
    main()
