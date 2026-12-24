import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize("state", ["normal", "stale", "no_data", "out_of_range"])
def test_room_metrics(monkeypatch, state):
    room = {"device_id": "esp32-01", "status": state,
            "temperature_range": [18, 24], "humidity_range": [35, 55],
            "latest": {"temperature": 21, "humidity": 60 if state == "out_of_range" else 40}}
    monkeypatch.setattr("app.main.rooms", lambda: {"server": room})
    result = TestClient(app).get("/metrics").text
    fresh = state in ("normal", "out_of_range")
    labels = '{device="esp32-01",room="server"}'
    assert f"iot_fresh{labels} {int(fresh)}.0" in result
    assert f"iot_temperature_max{labels} 24.0" in result
    assert (f"iot_temperature{labels}" in result) == fresh


def test_read_failure(monkeypatch):
    def fail(*args):
        raise TimeoutError()

    monkeypatch.setattr("app.main.influx.read_readings", fail)
    result = TestClient(app).get("/metrics")
    assert result.status_code == 200
    assert "iot_influx_up 0.0" in result.text
    assert "iot_fresh{" not in result.text
