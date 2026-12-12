"""CORS: the API answers browsers on the addresses in CORS_ORIGINS, and only those."""

import importlib

from fastapi.testclient import TestClient

import src.main


def make_client(monkeypatch, origins: str) -> TestClient:
    monkeypatch.setenv("CORS_ORIGINS", origins)
    return TestClient(importlib.reload(src.main).app)


def test_allowed_origin_gets_cors_header(monkeypatch):
    client = make_client(monkeypatch, "https://web.example.io, http://localhost:8080/")
    response = client.get("/api/health", headers={"Origin": "http://localhost:8080"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:8080"


def test_preflight_for_a_post(monkeypatch):
    client = make_client(monkeypatch, "https://web.example.io")
    response = client.options(
        "/api/trips/",
        headers={
            "Origin": "https://web.example.io",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://web.example.io"


def test_other_origin_gets_no_cors_header(monkeypatch):
    client = make_client(monkeypatch, "https://web.example.io")
    response = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_no_setting_means_no_cors(monkeypatch):
    client = make_client(monkeypatch, "")
    response = client.get("/api/health", headers={"Origin": "http://localhost:8080"})
    assert "access-control-allow-origin" not in response.headers
