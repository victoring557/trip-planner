"""Tests for the Travellers module. Owner: Jorge Plaza.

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

from src.bookings.schemas import BookingCreate
from src.bookings.service import create_booking
from src.database import Base, get_db
from src.main import app
from src.travellers import models  # noqa: F401  (registers the travellers table on Base)
from src.travellers.schemas import TravellerCreate
from src.travellers.service import (
    cost_per_person,
    create_traveller,
    delete_traveller,
    get_traveller,
    list_travellers,
    update_traveller,
)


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


def traveller(**changes):
    data = {"trip_id": 1, "name": "Ana"}
    data.update(changes)
    return data


def make_traveller(**changes) -> TravellerCreate:
    return TravellerCreate(**traveller(**changes))


def make_booking(**changes) -> BookingCreate:
    data = {
        "trip_id": 1,
        "kind": "hotel",
        "name": "Hotel Lisboa",
        "price": "100.00",
        "currency": "EUR",
        "date": "2026-07-01",
    }
    data.update(changes)
    return BookingCreate(**data)


# Logic (service) ----------------------------------------------------------


def test_cost_per_person_divides_booked_total(db):
    create_traveller(db, make_traveller(name="Ana"))
    create_traveller(db, make_traveller(name="Luis"))
    create_booking(db, make_booking(price="100.00", currency="EUR"))
    create_booking(db, make_booking(price="50.00", currency="EUR"))
    create_booking(db, make_booking(price="80.00", currency="USD"))
    for _ in range(4):
        create_traveller(db, make_traveller(trip_id=2, name="Sam"))
    create_booking(db, make_booking(trip_id=2, price="200.00", currency="EUR"))

    costs = cost_per_person(db, trip_id=1)
    assert [(c.trip_id, c.currency, c.travellers, c.total, c.cost_per_person) for c in costs] == [
        (1, "EUR", 2, Decimal("150.00"), Decimal("75.00")),
        (1, "USD", 2, Decimal("80.00"), Decimal("40.00")),
    ]


def test_cost_per_person_is_exact_with_cents(db):
    create_traveller(db, make_traveller(name="Ana"))
    create_traveller(db, make_traveller(name="Luis"))
    create_booking(db, make_booking(price="0.10"))
    create_booking(db, make_booking(price="0.20"))
    costs = cost_per_person(db, trip_id=1)
    assert costs[0].cost_per_person == Decimal("0.15")


def test_cost_per_person_rounds_to_the_cent(db):
    for name in ("Ana", "Luis", "Sam"):
        create_traveller(db, make_traveller(name=name))
    create_booking(db, make_booking(price="10.00"))
    costs = cost_per_person(db, trip_id=1)
    assert costs[0].cost_per_person == Decimal("3.33")


def test_cost_per_person_with_no_travellers_is_empty(db):
    create_booking(db, make_booking())
    assert cost_per_person(db) == []


def test_cost_per_person_with_no_bookings_is_empty(db):
    create_traveller(db, make_traveller())
    assert cost_per_person(db) == []


def test_service_create_get_update_delete(db):
    created = create_traveller(db, make_traveller())
    assert created.id == 1
    assert get_traveller(db, created.id).name == "Ana"

    updated = update_traveller(db, created.id, make_traveller(name="Ana Costa", trip_id=2))
    assert updated.name == "Ana Costa"
    assert updated.trip_id == 2

    assert delete_traveller(db, created.id) is True
    assert get_traveller(db, created.id) is None
    assert list_travellers(db) == []


def test_service_missing_traveller(db):
    assert get_traveller(db, 99) is None
    assert update_traveller(db, 99, make_traveller()) is None
    assert delete_traveller(db, 99) is False


# Endpoints ----------------------------------------------------------------


def test_create_traveller(client):
    response = client.post("/api/travellers/", json=traveller())
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["trip_id"] == 1
    assert body["name"] == "Ana"


def test_list_reads_the_database(client):
    client.post("/api/travellers/", json=traveller(name="Luis"))
    client.post("/api/travellers/", json=traveller(name="Ana"))

    response = client.get("/api/travellers/")
    assert response.status_code == 200
    assert [row["name"] for row in response.json()] == ["Luis", "Ana"]


def test_list_filters_by_trip(client):
    client.post("/api/travellers/", json=traveller(trip_id=1, name="Ana"))
    client.post("/api/travellers/", json=traveller(trip_id=2, name="Luis"))

    response = client.get("/api/travellers/", params={"trip_id": 2})
    assert [row["name"] for row in response.json()] == ["Luis"]


def test_get_one_traveller(client):
    traveller_id = client.post("/api/travellers/", json=traveller()).json()["id"]

    response = client.get(f"/api/travellers/{traveller_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Ana"

    missing = client.get("/api/travellers/999")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Traveller not found"


def test_update_traveller(client):
    traveller_id = client.post("/api/travellers/", json=traveller()).json()["id"]

    response = client.put(
        f"/api/travellers/{traveller_id}",
        json=traveller(name="Ana Costa", trip_id=2),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Ana Costa"
    assert body["trip_id"] == 2

    # The change was saved, not just returned.
    assert client.get(f"/api/travellers/{traveller_id}").json()["name"] == "Ana Costa"


def test_update_traveller_validation_and_missing(client):
    traveller_id = client.post("/api/travellers/", json=traveller()).json()["id"]

    assert (
        client.put(f"/api/travellers/{traveller_id}", json=traveller(name="   ")).status_code == 422
    )
    assert client.put("/api/travellers/999", json=traveller()).status_code == 404


def test_delete_traveller(client):
    traveller_id = client.post("/api/travellers/", json=traveller()).json()["id"]

    response = client.delete(f"/api/travellers/{traveller_id}")
    assert response.status_code == 204
    assert client.get(f"/api/travellers/{traveller_id}").status_code == 404
    assert client.get("/api/travellers/").json() == []

    assert client.delete(f"/api/travellers/{traveller_id}").status_code == 404


def test_delete_traveller_in_use_returns_409(client):
    ana = client.post("/api/travellers/", json=traveller(name="Ana")).json()["id"]
    luis = client.post("/api/travellers/", json=traveller(name="Luis")).json()["id"]
    expense = client.post(
        "/api/shared_costs/",
        json={
            "trip_id": 1,
            "paid_by_traveller_id": ana,
            "description": "Dinner",
            "amount": "20.00",
            "currency": "EUR",
            "spent_on": "2026-07-02",
            "split_with": [ana, luis],
        },
    )
    assert expense.status_code == 201

    for traveller_id in (ana, luis):
        response = client.delete(f"/api/travellers/{traveller_id}")
        assert response.status_code == 409
        assert "shared cost" in response.json()["detail"]
        assert client.get(f"/api/travellers/{traveller_id}").status_code == 200

    assert client.delete(f"/api/shared_costs/{expense.json()['id']}").status_code == 204

    settlement = client.post(
        "/api/settle_up/",
        json={
            "trip_id": 1,
            "from_traveller_id": luis,
            "to_traveller_id": ana,
            "amount": "10.00",
            "currency": "EUR",
            "date": "2026-07-03",
        },
    )
    assert settlement.status_code == 201
    response = client.delete(f"/api/travellers/{ana}")
    assert response.status_code == 409
    assert client.get(f"/api/travellers/{ana}").status_code == 200

    assert client.delete(f"/api/settle_up/{settlement.json()['id']}").status_code == 204
    assert client.delete(f"/api/travellers/{ana}").status_code == 204


def test_cost_per_person_endpoint(client):
    client.post("/api/travellers/", json=traveller(name="Ana"))
    client.post("/api/travellers/", json=traveller(name="Luis"))
    client.post("/api/bookings/", json=make_booking(price="100.00").model_dump(mode="json"))
    client.post("/api/bookings/", json=make_booking(price="50.00").model_dump(mode="json"))
    client.post(
        "/api/bookings/",
        json=make_booking(price="80.00", currency="USD").model_dump(mode="json"),
    )
    client.post("/api/travellers/", json=traveller(trip_id=2, name="Sam"))
    client.post(
        "/api/bookings/",
        json=make_booking(trip_id=2, price="500.00").model_dump(mode="json"),
    )

    response = client.get("/api/travellers/cost-per-person", params={"trip_id": 1})
    assert response.status_code == 200
    assert response.json() == [
        {
            "trip_id": 1,
            "currency": "EUR",
            "travellers": 2,
            "total": "150.00",
            "cost_per_person": "75.00",
        },
        {
            "trip_id": 1,
            "currency": "USD",
            "travellers": 2,
            "total": "80.00",
            "cost_per_person": "40.00",
        },
    ]


def test_blank_name_is_rejected(client):
    response = client.post("/api/travellers/", json=traveller(name="   "))
    assert response.status_code == 422


def test_missing_trip_is_not_found(client):
    missing = client.post("/api/travellers/", json=traveller(trip_id=999))
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Trip not found"

    traveller_id = client.post("/api/travellers/", json=traveller()).json()["id"]
    response = client.put(
        f"/api/travellers/{traveller_id}",
        json=traveller(name="Ana", trip_id=999),
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Trip not found"
