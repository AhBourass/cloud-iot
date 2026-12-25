import pytest
from fastapi import HTTPException
from starlette.requests import Request

from scripts import twin


@pytest.fixture
def simulator(monkeypatch):
    modes = {key: "normal" for key in twin.ROOMS}

    def control(room, mode=None):
        if mode:
            modes[room] = mode
        return modes[room]

    monkeypatch.setattr(twin, "control", control)
    monkeypatch.setattr(twin, "started", None)
    return modes


def request():
    return Request({"type": "http", "headers": [(b"x-demo", b"local")]})


def test_presentation(monkeypatch, simulator):
    clock = [100]
    monkeypatch.setattr(twin.time, "monotonic", lambda: clock[0])
    twin.scenario("all", "demo", request())
    for elapsed, expected in [
        (0, ["heat", "normal", "normal"]),
        (12, ["heat", "humidity", "normal"]),
        (24, ["heat", "humidity", "offline"]),
        (62, ["normal"] * 3),
        (105, ["normal"] * 3),
    ]:
        clock[0] = 100 + elapsed
        twin.tick()
        assert [simulator[k] for k in ("server", "lab", "equipment")] == expected
    assert twin.started is None


def test_manual_stop(simulator):
    twin.scenario("all", "demo", request())
    twin.tick()
    with pytest.raises(HTTPException) as exc:
        twin.scenario("server", "offline", request())
    assert exc.value.status_code == 409
    twin.scenario("all", "normal", request())
    twin.tick()
    assert set(simulator.values()) == {"normal"}
    assert twin.started is None


def test_invalid_history_room():
    with pytest.raises(HTTPException) as exc:
        twin.history("unknown")
    assert exc.value.status_code == 404


def test_reject_unmarked_commands(simulator):
    with pytest.raises(HTTPException) as exc:
        twin.scenario("all", "demo", Request({"type": "http", "headers": []}))
    assert exc.value.status_code == 403
