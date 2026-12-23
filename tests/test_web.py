import pytest
from fastapi.testclient import TestClient

from web import app as web


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "secret")
    monkeypatch.delenv("PUBLIC_VIEW", raising=False)
    return TestClient(web.app)


def test_the_page_is_locked_by_default(client):
    assert client.get("/").status_code == 401
    assert client.get("/", auth=("a", "wrong")).status_code == 401
    assert client.get("/", auth=("a", "secret")).status_code == 200


def test_a_public_demo_can_be_read_but_not_changed(client, monkeypatch):
    monkeypatch.setenv("PUBLIC_VIEW", "1")
    assert client.get("/").status_code == 200
    for path in ("/api/drafts/1/publish", "/api/review/1/reject", "/api/review/1/approve", "/api/products/details"):
        assert client.post(path, json={}).status_code == 401
