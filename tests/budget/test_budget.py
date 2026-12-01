"""Tests for the Budget module. Owner: Paul George.

Each test gets a fresh in-memory SQLite database, so the real
data/trip_planner.db file is never touched.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.budget import models  # noqa: F401  (registers the budgets table on Base)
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


def budget(**changes):
    data = {
        "trip_id": 1,
        "category": "food",
        "amount": "250.00",
        "currency": "eur",
    }
    data.update(changes)
    return data


def test_create_budget(client):
    response = client.post("/api/budget/", json=budget(category="  food  "))
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["trip_id"] == 1
    assert body["category"] == "food"
    assert body["amount"] == "250.00"
    assert body["currency"] == "EUR"


def test_list_reads_the_database(client):
    client.post("/api/budget/", json=budget(category="transport", amount="80.00"))
    client.post("/api/budget/", json=budget(category="food", amount="250.00"))

    response = client.get("/api/budget/")
    assert response.status_code == 200
    # Sorted by category, so food comes before transport.
    assert [row["category"] for row in response.json()] == ["food", "transport"]
    assert [row["amount"] for row in response.json()] == ["250.00", "80.00"]


def test_list_filters_by_trip(client):
    client.post("/api/budget/", json=budget(trip_id=1, category="food"))
    client.post("/api/budget/", json=budget(trip_id=2, category="lodging"))

    response = client.get("/api/budget/", params={"trip_id": 2})
    assert [row["category"] for row in response.json()] == ["lodging"]


def test_currency_defaults_to_eur(client):
    response = client.post(
        "/api/budget/",
        json={"trip_id": 1, "category": "activities", "amount": "40.00"},
    )
    assert response.status_code == 201
    assert response.json()["currency"] == "EUR"


def test_amount_as_float_is_rejected(client):
    response = client.post("/api/budget/", json=budget(amount=19.95))
    assert response.status_code == 422


def test_negative_amount_is_rejected(client):
    response = client.post("/api/budget/", json=budget(amount="-1.00"))
    assert response.status_code == 422


def test_zero_amount_is_allowed(client):
    response = client.post("/api/budget/", json=budget(amount="0.00"))
    assert response.status_code == 201
    assert response.json()["amount"] == "0.00"


def test_bad_currency_is_rejected(client):
    response = client.post("/api/budget/", json=budget(currency="euro"))
    assert response.status_code == 422


def test_blank_category_is_rejected(client):
    response = client.post("/api/budget/", json=budget(category="   "))
    assert response.status_code == 422
