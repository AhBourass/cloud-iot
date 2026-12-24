"""Métriques du dernier relevé valide par salle, recalculées à chaque collecte."""
from prometheus_client import CollectorRegistry, Gauge, generate_latest


def snapshot(data, mqtt):
    registry = CollectorRegistry()
    Gauge("iot_mqtt_up", "Connexion MQTT", registry=registry).set(mqtt)
    Gauge("iot_influx_up", "Lecture des salles", registry=registry).set(data is not None)
    if data is None:
        return generate_latest(registry)

    def gauge(name):
        return Gauge("iot_" + name, name, ["room", "device"], registry=registry)

    fresh = gauge("fresh")
    for key, room in data.items():
        fresh.labels(key, room["device_id"]).set(room["status"] in ("normal", "out_of_range"))
    for field in ("temperature", "humidity"):
        value = gauge(field)
        low, high = gauge(field + "_min"), gauge(field + "_max")
        for key, room in data.items():
            labels = key, room["device_id"]
            lower, upper = room[field + "_range"]
            low.labels(*labels).set(lower)
            high.labels(*labels).set(upper)
            if room["status"] in ("normal", "out_of_range"):
                value.labels(*labels).set(room["latest"][field])
    return generate_latest(registry)
