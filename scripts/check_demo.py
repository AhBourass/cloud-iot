"""Vérifie la chaîne de démonstration sans écrire de mesures de test."""
import json
import time
from datetime import datetime, timezone
from urllib.request import urlopen


def get(path):
    with urlopen("http://localhost:8000" + path, timeout=4) as response:
        return json.load(response)


def main():
    if get("/ready")["status"] != "ok":
        raise SystemExit("API indisponible")
    start = datetime.now(timezone.utc)
    pending = {room["device_id"] for room in get("/rooms").values()}
    deadline = time.monotonic() + 20
    while pending and time.monotonic() < deadline:
        for device in sorted(pending):
            data = get(f"/devices/{device}/readings?limit=1")
            if not data["readings"]:
                continue
            point = data["readings"][0]
            if datetime.fromisoformat(point["time"].replace("Z", "+00:00")) > start:
                print(device, point["time"], point["temperature"], point["humidity"])
                pending.remove(device)
        if pending:
            time.sleep(1)
    if pending:
        raise SystemExit("Aucune nouvelle mesure pour " + ", ".join(sorted(pending)))


if __name__ == "__main__":
    main()
