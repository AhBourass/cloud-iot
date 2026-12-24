import random
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rooms import ROOMS, status
from scripts.simulate_device import advance, payload


@pytest.mark.parametrize("room", ROOMS.values())
def test_cycle(room):
    rng = random.Random(7)
    state = None
    for step in range(300):
        state = advance(room, state, step, "normal", rng)
        assert room.temperature[0] <= state[0] <= room.temperature[1]
        assert room.humidity[0] <= state[1] <= room.humidity[1]
    for mode, index, threshold in [("heat", 0, 40), ("humidity", 1, 80)]:
        for step in range(8):
            state = advance(room, state, step, mode, rng)
        assert state[index] > threshold
        for step in range(15):
            state = advance(room, state, step, "normal", rng)
        assert room.temperature[0] <= state[0] <= room.temperature[1]
        assert room.humidity[0] <= state[1] <= room.humidity[1]
    assert payload(state, "offline") is None
    assert payload(state, "fault")["temperature"] == 500


def test_status():
    now = datetime.now(timezone.utc)
    room = ROOMS["server"]
    point = {"temperature": 24, "humidity": 45, "time": now.isoformat()}
    assert status(room, None, now) == "no_data"
    assert status(room, point, now) == "normal"
    assert status(room, dict(point, humidity=90), now) == "out_of_range"
    assert status(room, point, now + timedelta(seconds=15)) == "stale"


def test_rooms(monkeypatch):
    monkeypatch.setattr("app.main.influx.read_readings", lambda device, limit: [])
    data = TestClient(app).get("/rooms").json()
    assert set(data) == set(ROOMS)
    assert data["lab"]["device_id"] == "arduino-01"
    assert data["lab"]["status"] == "no_data"
