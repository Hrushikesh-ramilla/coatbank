"""Loopback role-play fixtures. No actor identity comes from an action body."""

import hashlib
import json


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


CARGO = "CB-003"
VOL, CARRIER, HUB = [digest(f"demo{i}") for i in range(3)]


def receiver(point):
    return digest("desk:" + point)


def role(actor):
    return (
        "Hub"
        if actor == HUB
        else "Volunteer 1"
        if actor == VOL
        else "Volunteer 2"
        if actor == CARRIER
        else "Member"
    )
