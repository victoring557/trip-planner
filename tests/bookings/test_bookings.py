"""Tests for the Bookings module. Owner: Victor Boros.

Each test gets a fresh in-memory SQLite database, so the real
data/trip_planner.db file is never touched.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.bookings import models  # noqa: F401  (registers the bookings table on Base)
from src.database import Base, get_db
from src.main import app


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
    # Not used as a context manager, so init_db doesn't run on startup.
    yield TestClient(app)
    app.dependency_overrides.clear()


def booking(**changes):
    data = {
        "trip_id": 1,
        "kind": "hotel",
        "name": "Hotel Lisboa, 3 nights",
        "price": "360.00",
        "currency": "eur",
        "date": "2026-07-01",
    }
    data.update(changes)
    return data


def test_create_booking(client):
    response = client.post("/api/bookings/", json=booking())
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["kind"] == "hotel"
    assert body["price"] == "360.00"
    assert body["currency"] == "EUR"


def test_list_reads_the_database(client):
    client.post(
        "/api/bookings/", json=booking(kind="activity", name="Tram tour", date="2026-07-03")
    )
    client.post("/api/bookings/", json=booking(kind="flight", name="MAD-LIS", date="2026-07-01"))

    response = client.get("/api/bookings/")
    assert response.status_code == 200
    # Sorted by date, so the flight comes first.
    assert [b["name"] for b in response.json()] == ["MAD-LIS", "Tram tour"]


def test_list_filters_by_trip(client):
    client.post("/api/bookings/", json=booking(trip_id=1))
    client.post("/api/bookings/", json=booking(trip_id=2, name="Hotel Porto"))

    response = client.get("/api/bookings/", params={"trip_id": 2})
    assert [b["name"] for b in response.json()] == ["Hotel Porto"]


def test_price_as_float_is_rejected(client):
    response = client.post("/api/bookings/", json=booking(price=19.95))
    assert response.status_code == 422


def test_unknown_kind_is_rejected(client):
    response = client.post("/api/bookings/", json=booking(kind="car"))
    assert response.status_code == 422


def test_bad_currency_is_rejected(client):
    response = client.post("/api/bookings/", json=booking(currency="euro"))
    assert response.status_code == 422
