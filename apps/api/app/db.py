from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import DB_PATH
from app.models import Base

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
    future=True,
)


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _migrate_accounts()


def _migrate_accounts() -> None:
    import json

    with engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(accounts)"))}
        if "note" not in cols:
            conn.execute(text("ALTER TABLE accounts ADD COLUMN note VARCHAR(120) DEFAULT ''"))
        if "chains_json" not in cols:
            conn.execute(text("ALTER TABLE accounts ADD COLUMN chains_json TEXT DEFAULT ''"))
        rows = conn.execute(text("SELECT id, chain, name, note, chains_json FROM accounts")).mappings().all()
        for row in rows:
            updates = {}
            if not (row["chains_json"] or "").strip() and row["chain"]:
                updates["chains_json"] = json.dumps([row["chain"]])
            if not (row["note"] or "").strip() and (row["name"] or "").strip():
                updates["note"] = row["name"]
            if updates:
                sets = ", ".join(f"{k} = :{k}" for k in updates)
                conn.execute(text(f"UPDATE accounts SET {sets} WHERE id = :id"), {**updates, "id": row["id"]})


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
