"""Local demo viewer. Only the simulator container runs this service."""
import json
import logging
import time
from contextlib import asynccontextmanager
from threading import Thread
from urllib.request import urlopen

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.rooms import ROOMS
from scripts.simulate_device import MODES, control, simulate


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
    return {"rooms": data, "modes": {k: control(k) for k in ROOMS},
            "alerts": rules["data"]["alerts"] if rules and rules.get("status") == "success"
            else None}


@app.post("/scenario/{room}/{mode}")
def scenario(room: str, mode: str, request: Request):
    if request.headers.get("x-demo") != "local":
        raise HTTPException(403)
    if room not in (*ROOMS, "all") or mode not in MODES:
        raise HTTPException(400)
    return {k: control(k, mode) for k in ROOMS if room in (k, "all")}


app.mount("/", StaticFiles(directory="web", html=True), name="viewer")
