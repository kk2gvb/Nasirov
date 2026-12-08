"""Создаёт учебные аккаунты. Только для локального запуска."""
from sqlmodel import Session, select
from database.connection import create_db_and_tables, engine
from models.users import User
from security import hash_password

if __name__ == "__main__":
    create_db_and_tables()
    with Session(engine) as session:
        for email, role in [("admin@example.com", "admin"), ("bio@example.com", "bioinformatician"), ("lab@example.com", "laboratory_technician")]:
            if not session.exec(select(User).where(User.email == email)).first():
                session.add(User(email=email, role=role, password=hash_password("demo-password")))
        session.commit()
    print("Учебные аккаунты: admin@example.com, bio@example.com, lab@example.com; пароль demo-password")
