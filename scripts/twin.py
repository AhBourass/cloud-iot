"""Local demo viewer. Only the simulator container runs this service."""
import json
import logging
import time
from contextlib import asynccontextmanager
from threading import Lock, Thread
from urllib.request import urlopen

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.rooms import ROOMS
from scripts.simulate_device import MODES, control, simulate


# One simulator process owns the timed demonstration, independent of browser tabs.
lock = Lock()
started = None
steps = [(0, "server", "heat"), (12, "lab", "humidity"), (24, "equipment", "offline")]


def tick():
    global started
    with lock:
        if started is None:
            return
        elapsed = time.monotonic() - started
        for delay, room, mode in steps:
            target = mode if delay <= elapsed < 62 else "normal"
            if control(room) != target:
                control(room, target)
        if elapsed >= 105:
            started = None


def timeline():
    while True:
        tick()
        time.sleep(0.5)


def publish():
    while True:
        try:
            simulate()
        except Exception:
            logging.exception("Simulation interrompue, nouvelle tentative dans 5 s")
            time.sleep(5)


@asynccontextmanager
async def lifespan(app):
    Thread(target=publish, daemon=True).start()
    Thread(target=timeline, daemon=True).start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


def read(url):
    try:
        with urlopen(url, timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


@app.get("/state")
def state():
    data = read("http://api:8000/rooms")
    rules = read("http://prometheus:9090/api/v1/alerts")
    start = started
    elapsed = int(time.monotonic() - start) if start is not None else None
    return {"elapsed": elapsed, "rooms": data, "modes": {k: control(k) for k in ROOMS},
            "alerts": rules["data"]["alerts"] if rules and rules.get("status") == "success"
            else None}


@app.post("/scenario/{room}/{mode}")
def scenario(room: str, mode: str, request: Request):
    if request.headers.get("x-demo") != "local":
        raise HTTPException(403)
    global started
    with lock:
        if room == "all" and mode == "demo":
            if started is not None:
                raise HTTPException(409)
            started = time.monotonic()
            return {"elapsed": 0}
        if room not in (*ROOMS, "all") or mode not in MODES:
            raise HTTPException(400)
        if started is not None and room != "all":
            raise HTTPException(409)
        started = None
        return {k: control(k, mode) for k in ROOMS if room in (k, "all")}


@app.get("/history/{room}")
def history(room: str):
    if room not in ROOMS:
        raise HTTPException(404)
    device = ROOMS[room].device
    data = read(f"http://api:8000/devices/{device}/readings?limit=60")
    if not data:
        raise HTTPException(503)
    return data["readings"]


app.mount("/", StaticFiles(directory="web", html=True), name="viewer")
