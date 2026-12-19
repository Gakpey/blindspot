"""Random entities and values so answers cannot be memorised."""
from __future__ import annotations

import random

FIRST = [
    "Meridian", "Aurora", "Cinder", "Halcyon", "Vantage", "Northwind", "Obsidian",
    "Solstice", "Tamarind", "Ironwood", "Quartz", "Marlowe", "Pemberton", "Kestrel",
]
SECOND = ["Vault", "Depot", "Foundry", "Relay", "Archive", "Yard", "Station", "Terminal"]
CODENAMES = ["ORION", "VELA", "HECTOR", "JUNO", "ATLAS", "MIRA", "CYGNUS", "LYRA"]


def random_entity(rng: random.Random) -> str:
    if rng.random() < 0.5:
        return f"{rng.choice(FIRST)} {rng.choice(SECOND)}"
    return f"{rng.choice(CODENAMES)}-{rng.randint(1, 99)}"


def random_code(rng: random.Random) -> str:
    letters = "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZ", k=3))
    return f"{letters}-{rng.randint(1000, 9999)}"


def entity_slug(entity: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in entity.upper())
