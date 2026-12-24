"""Simulation de trois capteurs MQTT pour la démonstration locale."""
import json
import math
import os
import time


def readings(step):
    for i in range(3):
        wave = math.sin(step / 12 + i)
        yield f"demo-{i+1:02}", {
            "temperature": round(20 + 2 * i + 1.5 * wave, 2),
            "humidity": round(60 - 5 * i - 4 * wave, 2),
        }


def main():
    import paho.mqtt.publish as publish

    auth = {"username": os.environ["MQTT_DEVICE_USER"],
            "password": os.environ["MQTT_DEVICE_PASSWORD"]}
    step = 0
    while True:
        messages = [(f"devices/{device}/telemetry", json.dumps(data), 1, False)
                    for device, data in readings(step)]
        publish.multiple(messages, hostname="mosquitto", auth=auth)
        print(f"Lot {step + 1} publié ({len(messages)} mesures)")
        step += 1
        time.sleep(5)


if __name__ == "__main__":
    main()
