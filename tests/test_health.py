import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class FakeMqtt:
    def __init__(self, connected):
        self._connected = connected

    def is_connected(self):
        return self._connected


def test_health_ok(monkeypatch):
    monkeypatch.setattr("app.main.influx.ping", lambda: True)
    monkeypatch.setattr(app.state, "mqtt", FakeMqtt(True), raising=False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "influxdb": True, "mqtt": True}


def test_health_degraded_when_influx_down(monkeypatch):
    monkeypatch.setattr("app.main.influx.ping", lambda: False)
    monkeypatch.setattr(app.state, "mqtt", FakeMqtt(True), raising=False)
    response = client.get("/health")
    body = response.json()
    assert body["status"] == "degraded"
    assert body["influxdb"] is False


@pytest.mark.parametrize("mqtt,db", [(True, True), (False, True), (True, False), (False, False)])
def test_readiness(monkeypatch, mqtt, db):
    monkeypatch.setattr("app.main.influx.ping", lambda: db)
    monkeypatch.setattr(app.state, "mqtt", FakeMqtt(mqtt), raising=False)
    response = client.get("/ready")
    assert response.status_code == (200 if mqtt and db else 503)
    assert response.json()["mqtt"] is mqtt
    assert response.json()["influxdb"] is db
    assert client.get("/health").status_code == 200


def test_database_timeout(monkeypatch):
    def timeout():
        raise TimeoutError()

    monkeypatch.setattr("app.main.influx.ping", timeout)
    assert client.get("/ready").json()["influxdb"] is False
    assert client.get("/ready").status_code == 503
    assert client.get("/live").status_code == 200
