"""Initialise une installation locale sans écraser les secrets existants."""
import json
import secrets
import subprocess
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ENV = Path(".env")


def load():
    return dict(line.split("=", 1) for line in ENV.read_text(encoding="utf-8-sig").splitlines()
                if "=" in line and not line.startswith("#"))


def save(values):
    tmp = ENV.with_suffix(".env.tmp")
    with tmp.open("x", encoding="utf8", newline="\n") as file:
        tmp.chmod(0o600)
        for key, value in values.items():
            file.write(f"{key}={value}\n")
    tmp.replace(ENV)


def influx(token, path, body=None, method=None):
    headers = {"Authorization": "Token " + token, "Content-Type": "application/json"}
    req = Request("http://127.0.0.1:8086/api/v2/" + path, headers=headers,
                  data=json.dumps(body).encode() if body else None, method=method)
    with urlopen(req, timeout=10) as response:
        return json.loads(response.read() or b"{}")


def provision(env):
    token = env["INFLUX_TOKEN"]
    query = urlencode({"name": env["INFLUX_BUCKET"], "org": env["INFLUX_ORG"]})
    bucket, = influx(token, "buckets?" + query)["buckets"]
    resource = {"type": "buckets", "id": bucket["id"], "orgID": bucket["orgID"]}
    for key, actions in [("INFLUX_API_TOKEN", ["read", "write"]),
                         ("INFLUX_GRAFANA_TOKEN", ["read"])]:
        if env.get(key):
            continue
        body = {"orgID": bucket["orgID"], "description": key,
                "permissions": [{"action": a, "resource": resource} for a in actions]}
        env[key] = influx(token, "authorizations", body)["token"]
        save(env)


def main():
    if not ENV.exists():
        env = {}
        for line in Path(".env.example").read_text(encoding="utf8").splitlines():
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                env[key] = value or secrets.token_hex(32)
        save(env)
    env = load()
    if any(not env.get(k) or env[k].startswith("change-me") for k in (
            "API_WRITE_KEY", "INFLUX_TOKEN", "INFLUX_PASSWORD", "GRAFANA_PASSWORD",
            "MQTT_API_PASSWORD", "MQTT_DEVICE_PASSWORD")):
        raise SystemExit("Configuration existante incomplète. Consulter le README.")
    subprocess.run(["docker", "compose", "up", "-d", "--wait", "influxdb"], check=True)
    provision(env)
    print("Configuration prête. Lancer docker compose --profile demo up -d --build")


if __name__ == "__main__":
    main()
