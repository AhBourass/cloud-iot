"""Profils partagés par l'API et le simulateur. Seuils de démonstration."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Room:
    device: str
    name: str
    temperature: tuple[int, int]
    humidity: tuple[int, int]


ROOMS = {
    "server": Room("esp32-01", "Salle des serveurs", (18, 24), (35, 55)),
    "lab": Room("arduino-01", "Laboratoire", (20, 27), (40, 65)),
    "equipment": Room("esp32-02", "Salle des équipements", (22, 30), (35, 60)),
}
INTERVAL = 5


def status(room, point, now):
    if not point:
        return "no_data"
    age = now - datetime.fromisoformat(point["time"])
    if age.total_seconds() >= 3 * INTERVAL:
        return "stale"
    for field in ("temperature", "humidity"):
        low, high = getattr(room, field)
        if not low <= point[field] <= high:
            return "out_of_range"
    return "normal"
