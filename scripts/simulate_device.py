"""Capteurs virtuels et commandes locales du profil demo."""
import argparse
import json
import math
import os
import random
import tempfile
import time
from pathlib import Path

from app.rooms import INTERVAL, ROOMS

MODES = ("normal", "heat", "humidity", "offline", "fault")


def advance(room, previous, step, mode, rng):
    """Inertie thermique et hygrométrique, avec une petite perturbation."""
    temp = sum(room.temperature) / 2
    hum = sum(room.humidity) / 2
    wave = math.sin(step / 15 + temp)
    target_t = 45 if mode == "heat" else temp + 1.3 * wave
    target_h = 90 if mode == "humidity" else hum - 3 * wave
    t, h = previous or (temp, hum)
    t += 0.32 * (target_t - t) + rng.uniform(-0.15, 0.15)
    h += 0.32 * (target_h - h) + rng.uniform(-0.4, 0.4)
    return t, h


def payload(state, mode):
    if mode == "offline":
        return None
    t, h = state
    return {"temperature": 500 if mode == "fault" else round(t, 2), "humidity": round(h, 2)}


def control(name, mode=None):
    path = Path("/tmp") / f"scenario-{name}"
    if mode:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as f:
            f.write(mode)
        os.replace(f.name, path)
    return path.read_text() if path.exists() else "normal"


def simulate():
    import paho.mqtt.publish as publish

    auth = {"username": os.environ["MQTT_DEVICE_USER"],
            "password": os.environ["MQTT_DEVICE_PASSWORD"]}
    states = {}
    rng = random.Random()
    step = 0
    while True:
        messages = []
        for name, room in ROOMS.items():
            mode = control(name)
            states[name] = advance(room, states.get(name), step, mode, rng)
            data = payload(states[name], mode)
            print(name, mode, data)
            if data is not None:
                topic = f"devices/{room.device}/telemetry"
                messages.append((topic, json.dumps(data), 1, False))
        if messages:
            publish.multiple(messages, hostname="mosquitto", auth=auth)
        step += 1
        time.sleep(INTERVAL)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("room", choices=[*ROOMS, "all", "status"])
    parser.add_argument("mode", nargs="?", choices=MODES)
    args = parser.parse_args()
    if (args.room == "status") != (args.mode is None):
        parser.error("Utiliser status seul ou une salle suivie du scénario")
    for name in ROOMS:
        if args.room in (name, "all", "status"):
            print(name, control(name, args.mode))


if __name__ == "__main__":
    main()
