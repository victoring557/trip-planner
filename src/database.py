"""Shared database setup. Owner: Matt Lassiouve (shared job: Database).

The engine comes from DATABASE_URL (SQLite file by default). Models inherit
from Base, and routers get a session from get_db.
"""

import os
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Local file by default, so the app runs without extra setup.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/trip_planner.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)

# SQLite only checks foreign keys when asked to, like a real server database does.
if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _foreign_keys_on(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Import each module's models so their tables are registered on Base.
    # A missing module, or one that is still an empty stub, must not stop startup.
    for module_name in (
        "src.trips.models",
        "src.travellers.models",
        "src.bookings.models",
        "src.shared_costs.models",
        "src.budget.models",
        "src.settle_up.models",
    ):
        try:
            __import__(module_name)
        except ImportError:
            continue

    # sqlite:///data/trip_planner.db needs the data folder to exist.
    if DATABASE_URL.startswith("sqlite:///"):
        db_file = DATABASE_URL.removeprefix("sqlite:///")
        folder = os.path.dirname(db_file)
        if folder:
            os.makedirs(folder, exist_ok=True)

    Base.metadata.create_all(bind=engine)
