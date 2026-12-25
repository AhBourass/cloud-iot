import logging
import secrets
from fastapi.security import APIKeyHeader
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app import config, influx, monitor
from app.models import Telemetry
from app.rooms import ROOMS, status
from app.mqtt_client import create_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.mqtt = create_client()
    yield
    app.state.mqtt.loop_stop()
    app.state.mqtt.disconnect()
    influx.client.close()


app = FastAPI(title="Cloud-IoT API", lifespan=lifespan)


@app.get("/live")
def live():
    return {"status": "ok"}


@app.get("/health")
def health():
    try:
        influx_ok = influx.ping()
    except Exception:
        logger.exception("Échec du contrôle InfluxDB")
        influx_ok = False
    mqtt_client = getattr(app.state, "mqtt", None)
    mqtt_ok = bool(mqtt_client and mqtt_client.is_connected())
    return {
        "status": "ok" if influx_ok and mqtt_ok else "degraded",
        "influxdb": influx_ok,
        "mqtt": mqtt_ok,
    }


@app.get("/ready", responses={503: {"description": "Dépendance indisponible"}})
def ready(response: Response):
    report = health()
    if report["status"] != "ok":
        response.status_code = 503
    return report


write_key = APIKeyHeader(name="X-API-Key", auto_error=False)


def authorize_write(key: str | None = Depends(write_key)):
    if not config.API_WRITE_KEY:
        raise HTTPException(503, "Écriture HTTP désactivée")
    if not key or not secrets.compare_digest(key.encode(), config.API_WRITE_KEY.encode()):
        raise HTTPException(401, "Clé API absente ou incorrecte")


@app.post("/devices/{device_id}/readings", status_code=201, dependencies=[Depends(authorize_write)])
def ingest(
    reading: Telemetry,
    device_id: str = Path(pattern=influx.DEVICE_ID_PATTERN),
):
    try:
        influx.write_reading(device_id, reading)
    except Exception:
        logger.exception("Écriture InfluxDB impossible")
        raise HTTPException(status_code=503, detail="InfluxDB indisponible")
    return {"device_id": device_id, "stored": True}


@app.get("/devices/{device_id}/readings")
def readings(
    device_id: str = Path(pattern=influx.DEVICE_ID_PATTERN),
    limit: int = Query(10, ge=1, le=100),
):
    try:
        data = influx.read_readings(device_id, limit)
    except Exception:
        logger.exception("Lecture InfluxDB impossible")
        raise HTTPException(status_code=503, detail="InfluxDB indisponible")
    return {"device_id": device_id, "count": len(data), "readings": data}


@app.get("/rooms")
def rooms():
    result = {}
    for key, room in ROOMS.items():
        try:
            readings = influx.read_readings(room.device, 1)
        except Exception:
            logger.exception("Lecture impossible pour %s", key)
            raise HTTPException(status_code=503, detail="InfluxDB indisponible")
        latest = readings[0] if readings else None
        result[key] = {
            "name": room.name,
            "device_id": room.device,
            "temperature_range": room.temperature,
            "humidity_range": room.humidity,
            "latest": latest,
            "status": status(room, latest, datetime.now(timezone.utc)),
        }
    return result


@app.get("/metrics")
def metrics():
    client = getattr(app.state, "mqtt", None)
    try:
        data = rooms()
    except HTTPException:
        data = None
    extra = monitor.snapshot(data, bool(client and client.is_connected()))
    return Response(generate_latest() + extra, media_type=CONTENT_TYPE_LATEST)
