"""One local exercise. The hub and carrier use separate issued sessions."""

import hashlib
import json
from copy import deepcopy

from fastapi import HTTPException

from .inventory import differences, inventory, pairs
from .solver import LOCKED, km, solve


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


CARGO = "CB-003"
HUB, CARRIER = digest("demo0"), digest("demo1")


def score(d, prior):
    # Compare solutions with different fixed cargo destinations using the
    # complete objective, including the carried pair omitted by each solve.
    plan = pairs(d)
    rows = [(d["j"][k], d["r"][s]) for k, s in plan.items()]
    return (
        len(rows),
        *(
            sum(r["priority"] == p for _, r in rows)
            for p in ("Critical", "High", "Standard")
        ),
        -sum(r["fit"][j["size"]] for j, r in rows),
        -sum(km(j, r) for j, r in rows),
        -len(prior.items() - plan.items()),
    )


def propose(d, actor, version):
    inventory(d)
    if d["version"] != version:
        raise HTTPException(409, "Drive changed. Refresh the list.")
    cargo = d["j"][CARGO]
    if actor != CARRIER or cargo.get("actor") != actor:
        raise HTTPException(403, "Carrier session required.")
    if cargo["status"] != "DIVERTED":
        raise HTTPException(409, "There is no cancelled stop to review.")
    occupied = {j["slot"] for j in d["j"].values() if j["status"] in LOCKED}
    old = pairs(d)
    candidates = []
    for slot, r in sorted(d["r"].items()):
        # Bounded sample. The carrier is on the outward leg, before the
        # first stop. Only stops on the original segment are reachable.
        if (
            slot in occupied
            or cargo["size"] not in r["fit"]
            or not cargo["km"] <= r["km"] <= d["cancelled"]["km"]
        ):
            continue
        trial = deepcopy(d)
        trial["j"][CARGO].update(status="IN_TRANSIT", slot=slot)
        solve(trial, old)
        inventory(trial, d)
        candidates.append(trial)
    if not candidates:
        return None
    best = max(candidates, key=lambda t: score(t, old))
    dest = best["r"][best["j"][CARGO]["slot"]]
    return dict(
        version=version,
        tag=CARGO,
        point=dest["point"],
        km=km(cargo, dest),
        **differences(d, best, CARGO),
    )


def transfer(d, m, actor):
    if m.tag != CARGO:
        raise HTTPException(409, "Not the affected jacket.")
    j = d["j"][m.tag]
    expected = {
        "cancel_stop": "IN_TRANSIT",
        "start_return": "DIVERTED",
        "receive": "RETURNING",
        "reroute": "DIVERTED",
    }
    if actor != (HUB if m.op in ("cancel_stop", "receive") else CARRIER):
        raise HTTPException(403, "Wrong session for this handoff.")
    if j["status"] != expected[m.op] or j.get("actor") != CARRIER:
        raise HTTPException(409, "The jacket has changed hands or destination.")
    if m.op == "cancel_stop":
        if j["slot"] != "D" or "cancelled" in d:
            raise HTTPException(409, "Only the original stop can cancel.")
        stop = d["r"].pop(j["slot"])
        d["cancelled"] = dict(slot=j["slot"], point=stop["point"], km=stop["km"])
        j.update(status="DIVERTED", slot=None)
    elif m.op == "reroute":
        offer = propose(d, actor, m.version)
        if not offer or offer["assignments"] != m.assignments:
            raise HTTPException(409, "Route changed. Review it again.")
        j.update(status="IN_TRANSIT", slot=offer["assignments"][m.tag])
    elif m.op == "start_return":
        j.update(status="RETURNING")
    else:
        d["returned"] = True
        j.update(status="AVAILABLE")
        j.pop("actor")
