"""Tests for the Trips module. Owner: Carlos Parra.

Each test uses its own in-memory SQLite database, so the local
data/trip_planner.db file is never touched.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database import Base, get_db
from src.main import app
from src.trips import models  # noqa: F401  (registers the trips table on Base)
from src.trips.service import trip_length_days


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so the app's startup (init_db) does not run.
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_trip_length_counts_both_days():
    assert trip_length_days(date(2026, 7, 1), date(2026, 7, 3)) == 3
    assert trip_length_days(date(2026, 7, 1), date(2026, 7, 1)) == 1


def test_create_trip(client):
    response = client.post(
        "/api/trips/",
        json={
            "name": "Summer in Lisbon",
            "destination": "Lisbon",
            "start_date": "2026-07-01",
            "end_date": "2026-07-05",
        },
    )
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


def test_end_before_start_is_rejected(client):
    response = client.post(
        "/api/trips/",
        json={
            "name": "Backwards",
            "destination": "Rome",
            "start_date": "2026-07-05",
            "end_date": "2026-07-01",
        },
    )
    assert response.status_code == 422


def test_blank_name_is_rejected(client):
    response = client.post(
        "/api/trips/",
        json={
            "name": "   ",
            "destination": "Rome",
            "start_date": "2026-07-01",
            "end_date": "2026-07-02",
        },
    )
    assert response.status_code == 422
