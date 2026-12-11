"""Tests for the Bookings module. Owner: Victor Boros.

Logic tests call the service directly; endpoint tests go through the API.
Each test uses its own in-memory SQLite database, so the local
data/trip_planner.db file is never touched.
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.bookings import models  # noqa: F401  (registers the bookings table on Base)
from src.bookings.schemas import BookingCreate
from src.bookings.service import (
    create_booking,
    delete_booking,
    get_booking,
    list_bookings,
    trip_totals,
    update_booking,
)
from src.database import Base, get_db
from src.main import app


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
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
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so init_db doesn't run on startup.
    test_client = TestClient(app)
    # Create and update need a real trip. Two trips cover trip_id 1 and 2.
    for name, destination in (("Summer in Lisbon", "Lisbon"), ("Porto", "Porto")):
        created = test_client.post(
            "/api/trips/",
            json={
                "name": name,
                "destination": destination,
                "start_date": "2026-07-01",
                "end_date": "2026-07-05",
            },
        )
        assert created.status_code == 201
    yield test_client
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


def make_booking(**changes) -> BookingCreate:
    return BookingCreate(**booking(**changes))


# Logic (service) ----------------------------------------------------------


def test_totals_add_up_per_trip_and_currency(db):
    create_booking(db, make_booking(trip_id=1, price="100.00", currency="EUR"))
    create_booking(db, make_booking(trip_id=1, price="50.00", currency="EUR"))
    create_booking(db, make_booking(trip_id=1, price="80.00", currency="USD"))
    create_booking(db, make_booking(trip_id=2, price="200.00", currency="EUR"))

    totals = trip_totals(db, trip_id=1)
    assert [(t.trip_id, t.currency, t.total, t.bookings) for t in totals] == [
        (1, "EUR", Decimal("150.00"), 2),
        (1, "USD", Decimal("80.00"), 1),
    ]


def test_totals_are_exact_with_cents(db):
    create_booking(db, make_booking(price="0.10"))
    create_booking(db, make_booking(price="0.20"))
    totals = trip_totals(db, trip_id=1)
    assert totals[0].total == Decimal("0.30")


def test_totals_of_no_bookings_is_empty(db):
    assert trip_totals(db) == []


def test_service_create_get_update_delete(db):
    created = create_booking(db, make_booking())
    assert created.id == 1
    assert get_booking(db, created.id).name == "Hotel Lisboa, 3 nights"

    updated = update_booking(db, created.id, make_booking(name="Hotel Porto", price="400.00"))
    assert updated.name == "Hotel Porto"
    assert updated.price == Decimal("400.00")

    assert delete_booking(db, created.id) is True
    assert get_booking(db, created.id) is None
    assert list_bookings(db) == []


def test_service_missing_booking(db):
    assert get_booking(db, 99) is None
    assert update_booking(db, 99, make_booking()) is None
    assert delete_booking(db, 99) is False


# Endpoints ----------------------------------------------------------------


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


def test_get_one_booking(client):
    booking_id = client.post("/api/bookings/", json=booking()).json()["id"]

    response = client.get(f"/api/bookings/{booking_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Hotel Lisboa, 3 nights"

    assert client.get("/api/bookings/999").status_code == 404


def test_update_booking(client):
    booking_id = client.post("/api/bookings/", json=booking()).json()["id"]

    response = client.put(
        f"/api/bookings/{booking_id}",
        json=booking(name="Hotel Porto, 4 nights", price="480.00"),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Hotel Porto, 4 nights"
    assert body["price"] == "480.00"

    # The change was saved, not just returned.
    assert client.get(f"/api/bookings/{booking_id}").json()["name"] == "Hotel Porto, 4 nights"


def test_update_booking_validation_and_missing(client):
    booking_id = client.post("/api/bookings/", json=booking()).json()["id"]

    invalid = booking(price=-10.00)
    assert client.put(f"/api/bookings/{booking_id}", json=invalid).status_code == 422
    assert client.put("/api/bookings/999", json=booking()).status_code == 404


def test_delete_booking(client):
    booking_id = client.post("/api/bookings/", json=booking()).json()["id"]

    response = client.delete(f"/api/bookings/{booking_id}")
    assert response.status_code == 204
    assert client.get(f"/api/bookings/{booking_id}").status_code == 404
    assert client.get("/api/bookings/").json() == []

    assert client.delete(f"/api/bookings/{booking_id}").status_code == 404


def test_totals_endpoint(client):
    client.post("/api/bookings/", json=booking(price="100.00", currency="EUR"))
    client.post("/api/bookings/", json=booking(price="50.00", currency="EUR"))
    client.post("/api/bookings/", json=booking(price="80.00", currency="USD"))
    client.post("/api/bookings/", json=booking(trip_id=2, price="500.00", currency="EUR"))

    response = client.get("/api/bookings/totals", params={"trip_id": 1})
    assert response.status_code == 200
    assert response.json() == [
        {"trip_id": 1, "currency": "EUR", "total": "150.00", "bookings": 2},
        {"trip_id": 1, "currency": "USD", "total": "80.00", "bookings": 1},
    ]


def test_price_as_float_is_rejected(client):
    response = client.post("/api/bookings/", json=booking(price=19.95))
    assert response.status_code == 422


def test_unknown_kind_is_rejected(client):
    response = client.post("/api/bookings/", json=booking(kind="car"))
    assert response.status_code == 422


def test_bad_currency_is_rejected(client):
    response = client.post("/api/bookings/", json=booking(currency="euro"))
    assert response.status_code == 422


def test_missing_trip_is_not_found(client):
    missing = client.post("/api/bookings/", json=booking(trip_id=999))
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Trip not found"

    booking_id = client.post("/api/bookings/", json=booking()).json()["id"]
    response = client.put(f"/api/bookings/{booking_id}", json=booking(trip_id=999))
    assert response.status_code == 404
    assert response.json()["detail"] == "Trip not found"
    # The booking was not changed.
    assert client.get(f"/api/bookings/{booking_id}").json()["trip_id"] == 1
