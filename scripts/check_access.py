"""Tests d’intégration sur la pile locale. Écrit un point sur le boîtier ci-check."""
import json
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from bootstrap import load


def check_http(key, expected):
    url = "http://127.0.0.1:8000/devices/ci-check/readings"
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-API-Key"] = key
    request = Request(url, data=b'{"temperature":21,"humidity":50}', headers=headers)
    try:
        with urlopen(request, timeout=5) as response:
            code = response.status
    except HTTPError as error:
        code = error.code
    if code != expected:
        raise SystemExit(f"HTTP {code}, attendu {expected}")
    print("HTTP", code)


def main():
    check_http(None, 401)
    check_http("invalid", 401)
    check_http(load()["API_WRITE_KEY"], 201)
    command = ('mosquitto_pub -d -V mqttv5 -q 1 -h localhost '
               '-u "$MQTT_API_USER" -P "$MQTT_API_PASSWORD" '
               '-t devices/esp32-01/telemetry -m "{}"')
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "mosquitto", "sh", "-c", command],
        capture_output=True, timeout=15)
    if b"RC:135" not in result.stdout + result.stderr:
        raise SystemExit("Refus MQTT attendu (PUBACK 135)")
    print("MQTT : publication API refusée")
    config = json.loads(subprocess.check_output(
        ["docker", "compose", "--profile", "demo", "config", "--format", "json"]))
    for service in config["services"].values():
        for port in service.get("ports", []):
            if port.get("host_ip") != "127.0.0.1":
                raise SystemExit("Un port est accessible hors de la machine")
    with urlopen("http://127.0.0.1:8080/state", timeout=6) as response:
        state = json.load(response)
    if set(state["rooms"] or {}) != {"server", "lab", "equipment"} or state["alerts"] is None:
        raise SystemExit("Jumeau incomplet")
    print("Ports locaux et jumeau vérifiés")


if __name__ == "__main__":
    main()
