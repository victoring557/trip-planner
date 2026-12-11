"""Tests for the Trips module. Owner: Carlos Parra.

Logic tests call the service directly; endpoint tests go through the API.
Each test uses its own in-memory SQLite database, so the local
data/trip_planner.db file is never touched.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database import Base, get_db
from src.main import app
from src.trips import models  # noqa: F401  (registers the trips table on Base)
from src.trips.schemas import TripCreate
from src.trips.service import (
    TripInUseError,
    create_trip,
    delete_trip,
    get_trip,
    list_trips,
    trip_length_days,
    update_trip,
)

LISBON = {
    "name": "Summer in Lisbon",
    "destination": "Lisbon",
    "start_date": "2026-07-01",
    "end_date": "2026-07-05",
}


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # SQLite only checks foreign keys when asked to, like a real server database does.
    @event.listens_for(engine, "connect")
    def _foreign_keys_on(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    yield session
    session.close()


@pytest.fixture
def client(engine):
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so the app's startup (init_db) does not run.
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_trip(**changes) -> TripCreate:
    return TripCreate(**{**LISBON, **changes})


# Logic (service) ----------------------------------------------------------


def test_trip_length_counts_both_days():
    assert trip_length_days(date(2026, 7, 1), date(2026, 7, 3)) == 3
    assert trip_length_days(date(2026, 7, 1), date(2026, 7, 1)) == 1


def test_trip_length_across_months_and_leap_day():
    assert trip_length_days(date(2026, 1, 30), date(2026, 2, 2)) == 4
    assert trip_length_days(date(2028, 2, 28), date(2028, 3, 1)) == 3


def test_service_create_get_update_delete(db):
    created = create_trip(db, make_trip())
    assert created.length_days == 5
    assert get_trip(db, created.id) == created

    updated = update_trip(db, created.id, make_trip(name="Lisbon, longer", end_date="2026-07-10"))
    assert updated.name == "Lisbon, longer"
    assert updated.length_days == 10

    assert delete_trip(db, created.id) is True
    assert get_trip(db, created.id) is None
    assert list_trips(db) == []


def test_service_missing_trip(db):
    assert get_trip(db, 99) is None
    assert update_trip(db, 99, make_trip()) is None
    assert delete_trip(db, 99) is False


def test_service_delete_refused_when_referenced(db, engine):
    trip = create_trip(db, make_trip())
    # A stand-in for another module's table that points to trips.id
    # (the travellers table does this), so this test doesn't depend on that module.
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE trip_refs (trip_id INTEGER REFERENCES trips(id))"))
        connection.execute(text("INSERT INTO trip_refs (trip_id) VALUES (:id)"), {"id": trip.id})

    with pytest.raises(TripInUseError):
        delete_trip(db, trip.id)
    assert get_trip(db, trip.id) is not None


def test_schema_rejects_end_before_start_and_blank_name():
    with pytest.raises(ValueError):
        make_trip(start_date="2026-07-05", end_date="2026-07-01")
    with pytest.raises(ValueError):
        make_trip(name="   ")


# Endpoints ----------------------------------------------------------------


def test_create_trip(client):
    response = client.post("/api/trips/", json=LISBON)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["start_date"] == "2026-07-01"
    assert body["length_days"] == 5


def test_list_trips_reads_the_database(client):
    for name, start, end in [
        ("Later trip", "2026-09-10", "2026-09-12"),
        ("Earlier trip", "2026-06-01", "2026-06-01"),
    ]:
        client.post(
            "/api/trips/",
            json={"name": name, "destination": "Madrid", "start_date": start, "end_date": end},
        )

    response = client.get("/api/trips/")
    assert response.status_code == 200
    trips = response.json()
    assert [trip["name"] for trip in trips] == ["Earlier trip", "Later trip"]
    assert [trip["length_days"] for trip in trips] == [1, 3]


def test_get_one_trip(client):
    trip_id = client.post("/api/trips/", json=LISBON).json()["id"]

    response = client.get(f"/api/trips/{trip_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Summer in Lisbon"

    assert client.get("/api/trips/999").status_code == 404


def test_update_trip(client):
    trip_id = client.post("/api/trips/", json=LISBON).json()["id"]

    response = client.put(
        f"/api/trips/{trip_id}",
        json={**LISBON, "destination": "Porto", "end_date": "2026-07-02"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["destination"] == "Porto"
    assert body["length_days"] == 2

    # The change was saved, not just returned.
    assert client.get(f"/api/trips/{trip_id}").json()["destination"] == "Porto"


def test_update_trip_validation_and_missing(client):
    trip_id = client.post("/api/trips/", json=LISBON).json()["id"]

    backwards = {**LISBON, "start_date": "2026-07-05", "end_date": "2026-07-01"}
    assert client.put(f"/api/trips/{trip_id}", json=backwards).status_code == 422
    assert client.put("/api/trips/999", json=LISBON).status_code == 404


def test_delete_trip(client):
    trip_id = client.post("/api/trips/", json=LISBON).json()["id"]

    response = client.delete(f"/api/trips/{trip_id}")
    assert response.status_code == 204
    assert client.get(f"/api/trips/{trip_id}").status_code == 404
    assert client.get("/api/trips/").json() == []

    assert client.delete(f"/api/trips/{trip_id}").status_code == 404


def test_delete_trip_in_use_returns_409(client, engine):
    trip_id = client.post("/api/trips/", json=LISBON).json()["id"]
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE trip_refs (trip_id INTEGER REFERENCES trips(id))"))
        connection.execute(text("INSERT INTO trip_refs (trip_id) VALUES (:id)"), {"id": trip_id})

    response = client.delete(f"/api/trips/{trip_id}")
    assert response.status_code == 409
    assert client.get(f"/api/trips/{trip_id}").status_code == 200


def test_delete_trip_with_traveller_returns_409(client):
    trip_id = client.post("/api/trips/", json=LISBON).json()["id"]
    created = client.post("/api/travellers/", json={"trip_id": trip_id, "name": "Ana"})
    assert created.status_code == 201

    response = client.delete(f"/api/trips/{trip_id}")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "This trip still has travellers or other data. Remove them first."
    )
    # The trip and the traveller are both still there.
    assert client.get(f"/api/trips/{trip_id}").status_code == 200
    assert client.get("/api/travellers/").json() != []


def test_app_engine_enables_sqlite_foreign_keys():
    import sqlite3

    from src.database import _foreign_keys_on

    raw = sqlite3.connect(":memory:")
    try:
        assert raw.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        _foreign_keys_on(raw, None)
        assert raw.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        raw.close()


def test_end_before_start_is_rejected(client):
    response = client.post(
        "/api/trips/",
        json={**LISBON, "start_date": "2026-07-05", "end_date": "2026-07-01"},
    )
    assert response.status_code == 422


def test_blank_name_is_rejected(client):
    response = client.post("/api/trips/", json={**LISBON, "name": "   "})
    assert response.status_code == 422
