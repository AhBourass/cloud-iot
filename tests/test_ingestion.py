import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.mqtt_client import handle_message

client = TestClient(app, headers={"X-API-Key": "test-only"})


@pytest.fixture(autouse=True)
def configure_key(monkeypatch):
    monkeypatch.setattr("app.config.API_WRITE_KEY", "test-only")


@pytest.mark.parametrize("expected,provided,code", [
    ("test-only", None, 401), ("test-only", "wrong", 401), ("", "test-only", 503),
])
def test_write_protection(monkeypatch, expected, provided, code):
    monkeypatch.setattr("app.config.API_WRITE_KEY", expected)
    writes = []
    monkeypatch.setattr("app.main.influx.write_reading", lambda *args: writes.append(args))
    headers = {"X-API-Key": provided} if provided else {}
    response = TestClient(app).post("/devices/test/readings", headers=headers,
                                    json={"temperature": 21, "humidity": 45})
    assert response.status_code == code
    assert not writes


TOPIC = "devices/esp32-01/telemetry"


def test_handle_message_valid(monkeypatch):
    saved = []
    monkeypatch.setattr("app.mqtt_client.write_reading", lambda d, r: saved.append(d))
    payload = json.dumps({"temperature": 23.4, "humidity": 55.2}).encode()
    assert handle_message(TOPIC, payload) is True
    assert saved == ["esp32-01"]


def test_handle_message_invalid_values(monkeypatch):
    saved = []
    monkeypatch.setattr("app.mqtt_client.write_reading", lambda d, r: saved.append(d))
    assert handle_message(TOPIC, b'{"temperature": 500}') is False
    assert saved == []


def test_handle_message_not_json(monkeypatch):
    monkeypatch.setattr("app.mqtt_client.write_reading", lambda d, r: None)
    assert handle_message(TOPIC, b"pas du json") is False


def test_handle_message_bad_topic(monkeypatch):
    monkeypatch.setattr("app.mqtt_client.write_reading", lambda d, r: None)
    payload = b'{"temperature": 20, "humidity": 50}'
    assert handle_message("devices/telemetry", payload) is False


def test_handle_message_influx_error(monkeypatch):
    def boom(device_id, reading):
        raise RuntimeError("influx down")

    monkeypatch.setattr("app.mqtt_client.write_reading", boom)
    payload = b'{"temperature": 20, "humidity": 50}'
    assert handle_message(TOPIC, payload) is False


def test_post_reading_stores(monkeypatch):
    saved = []
    monkeypatch.setattr("app.main.influx.write_reading", lambda d, r: saved.append(d))
    response = client.post(
        "/devices/esp32-01/readings",
        json={"temperature": 21.5, "humidity": 40},
    )
    assert response.status_code == 201
    assert saved == ["esp32-01"]


def test_post_reading_invalid_payload():
    response = client.post("/devices/esp32-01/readings", json={"temperature": 500})
    assert response.status_code == 422


@pytest.mark.parametrize("topic", [
    "other/esp32/telemetry", "devices/esp32/commands", "devices//telemetry",
    "devices/bad id/telemetry", "devices/abc\n/telemetry", "devices/a/b/telemetry",
    f"devices/{'a' * 65}/telemetry",
])
def test_reject_wrong_topic(monkeypatch, topic):
    writes = []
    monkeypatch.setattr("app.mqtt_client.write_reading", lambda *args: writes.append(args))
    assert not handle_message(topic, b'{"temperature": 21, "humidity": 50}')
    assert not writes


@pytest.mark.parametrize("data", [
    {"temperature": True, "humidity": 50},
    {"temperature": 22, "humidity": "50"},
    {"temperature": 22, "humidity": 50, "unexpected": 1},
])
def test_strict_input_on_both_routes(monkeypatch, data):
    writes = []
    for module in ("app.main.influx", "app.mqtt_client"):
        monkeypatch.setattr(module + ".write_reading", lambda *args: writes.append(args))
    assert not handle_message(TOPIC, json.dumps(data).encode())
    assert client.post("/devices/test/readings", json=data).status_code == 422
    assert not writes
