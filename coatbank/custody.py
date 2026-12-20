"""Custody changes on the same versioned document as the allocation."""

import time
from uuid import uuid4
from copy import deepcopy
from fastapi import HTTPException
from .inventory import differences, inventory, pairs
from .solver import LOCKED, km, solve
from .roles import (
    CARRIER as CARRIER,
    CARGO as CARGO,
    HUB,
    role,
    receiver,
    digest as digest,
)


def require(condition, reason="Review the updated drive.", code=409):
    if not condition:
        raise HTTPException(code, reason)


def group(r, slot):
    return r.get("group", slot)


def resize(d, slot, count, actor):
    require(actor == HUB, "Hub session required.", 403)
    require(slot in d["r"])
    root = group(d["r"][slot], slot)
    members = [s for s, r in d["r"].items() if group(r, s) == root]
    require(count != len(members), "Choose a different quantity.")
    template = d["r"][slot]
    byslot = {s: k for k, s in pairs(d).items()}

    def rank(s):
        tag = byslot.get(s)
        state = d["j"][tag]["status"] if tag else None
        return (
            ["DELIVERED", "IN_TRANSIT", "RESERVED", "PLANNED", None].index(state),
            tag or "",
            s,
        )

    kept = sorted(members, key=rank)[:count]
    change = dict(
        group=root,
        point=template["point"],
        before=len(members),
        after=count,
        kept=[byslot[s] for s in kept if s in byslot],
        surplus=[],
        released=[],
    )
    for s in sorted(set(members) - set(kept)):
        r = d["r"].pop(s)
        if s not in byslot:
            continue
        tag = byslot[s]
        j = d["j"][tag]
        require(j["status"] != "DELIVERED", "Cannot remove delivered jackets.")
        require(not j.get("manifest"), "Reconcile the handover first.")
        if j["status"] == "IN_TRANSIT":
            require(j.get("actor"), "Carrier identity missing.")
            j.update(
                status="DIVERTED",
                slot=None,
                origin=dict(slot=s, point=r["point"], km=r["km"]),
            )
            change["surplus"].append(tag)
        else:
            release(j)
            change["released"].append(tag)
    for n in range(count - len(members)):
        i = 2
        while (key := f"{root[:14]}-{i}") in d["r"] or key == root:
            i += 1
        d["r"][key] = dict(template, group=root)
    d["change"] = change
    return change


def release(j):
    j.update(status="AVAILABLE", slot=None)
    for key in ("actor", "lease", "until", "origin"):
        j.pop(key, None)


def reserve(j, slot, actor):
    j.update(
        slot=slot,
        status="RESERVED",
        actor=actor,
        lease=uuid4().hex,
        until=int(time.time()) + 300,
    )


def pickup(d, m, actor):
    j = d["j"].get(m.tag)
    require(
        j and j["status"] == "RESERVED" and j["lease"] == m.lease,
        "Reservation changed.",
    )
    if m.op == "expire":
        require(
            actor == "clock" and time.time() >= j["until"],
            "Only expired holds can be released.",
            403,
        )
        release(j)
    else:
        require(j["actor"] == actor, "Only the reserving volunteer can pick up.", 403)
        require(time.time() < j["until"], "Reservation expired.")
        j.update(status="IN_TRANSIT")
        del j["lease"], j["until"]


def handover(d, m, actor):
    j = d["j"].get(m.tag)
    require(
        j and j["status"] == "IN_TRANSIT" and j.get("actor"),
        "Check the active manifest.",
    )
    point = d["r"][j["slot"]]["point"]
    docs = d.setdefault("reports", {})
    key = j.get("manifest")
    if m.op == "reconcile":
        require(actor == HUB, "Hub review required.", 403)
        require(key and docs[key].get("mismatch"), "No discrepancy to reopen.")
        for tag in docs.pop(key)["expected"]:
            d["j"][tag].pop("manifest")
        return
    side = "carrier" if actor == j["actor"] else "shelter"
    require(
        side == "carrier" or actor == receiver(point),
        "Carrier or receiving shelter required.",
        403,
    )
    if not key:
        key = uuid4().hex
        units = sorted(
            k
            for k, v in d["j"].items()
            if v["status"] == "IN_TRANSIT"
            and v.get("actor") == j["actor"]
            and not v.get("manifest")
            and d["r"][v["slot"]]["point"] == point
        )
        docs[key] = dict(expected=units, revision=m.version, point=point)
        for tag in units:
            d["j"][tag]["manifest"] = key
    doc = docs[key]
    require(side not in doc, "Report already submitted. Check the other side.")
    require(len(set(m.tags)) == len(m.tags), "Duplicate tag.")
    doc[side] = sorted(m.tags)
    if "carrier" in doc and "shelter" in doc:
        if doc["carrier"] != doc["shelter"] or doc["carrier"] != doc["expected"]:
            doc["mismatch"] = True
        else:
            for tag in doc["expected"]:
                coat = d["j"][tag]
                coat.update(status="DELIVERED")
                coat.pop("manifest")
            del docs[key]


def history(before, d, m, actor):
    if m.op == "reset":
        return

    def loc(state, coat):
        slot = coat.get("slot")
        return (
            state["r"][slot]["point"] if slot else coat.get("origin", {}).get("point")
        )

    for tag, j in d["j"].items():
        prior = before["j"].get(tag, {})
        if prior == j and not (m.op == "report" and tag == m.tag):
            continue
        who = (
            "Shelter"
            if m.op == "report" and prior.get("actor") != actor
            else "Timer"
            if m.op == "expire"
            else role(actor)
        )
        log = d.setdefault("history", {}).setdefault(tag, [])
        log.append(
            dict(
                at=int(time.time()),
                version=before["version"] + 1,
                role=who,
                action=m.op,
                old=loc(before, prior),
                new=loc(d, j),
                status=j["status"],
            )
        )
        del log[:-8]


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


def propose(d, actor, version, tag=None):
    inventory(d)
    require(d["version"] == version)
    if tag is None:
        choices = [
            k
            for k, v in d["j"].items()
            if v["status"] == "DIVERTED" and v.get("actor") == actor
        ]
        require(len(choices) == 1, "Choose the carried tag.")
        tag = choices[0]
    cargo = d["j"].get(tag)
    require(cargo and cargo.get("actor") == actor, "Carrier session required.", 403)
    require(cargo["status"] == "DIVERTED", "No destination to review.")
    origin = cargo.get("origin") or d.get("cancelled")
    require(origin, "Missing route origin.")
    occupied = {j["slot"] for j in d["j"].values() if j["status"] in LOCKED}
    old = pairs(d)
    best = None
    for slot, r in sorted(d["r"].items()):
        if (
            slot in occupied
            or cargo["size"] not in r["fit"]
            or not min(cargo["km"], origin["km"])
            <= r["km"]
            <= max(cargo["km"], origin["km"])
        ):
            continue
        trial = deepcopy(d)
        trial["j"][tag].update(status="IN_TRANSIT", slot=slot)
        solve(trial, old)
        inventory(trial, d)
        if len(pairs(trial)) > len(old) and (
            best is None or score(trial, old) > score(best, old)
        ):
            best = trial
    if best is None:
        return None
    dest = best["r"][best["j"][tag]["slot"]]
    return dict(
        version=version,
        tag=tag,
        point=dest["point"],
        old=origin["point"],
        km=km(cargo, dest),
        **differences(d, best, tag),
    )


def transfer(d, m, actor):
    j = d["j"].get(m.tag)
    require(j, "Unknown jacket.")
    expected = {
        "cancel_stop": "IN_TRANSIT",
        "start_return": "DIVERTED",
        "receive": "RETURNING",
        "reroute": "DIVERTED",
    }
    require(
        actor == (HUB if m.op in ("cancel_stop", "receive") else j.get("actor")),
        "Wrong session for this handoff.",
        403,
    )
    require(
        j["status"] == expected[m.op], "The jacket has changed hands or destination."
    )
    if m.op == "cancel_stop":
        resize(d, j["slot"], 0, actor)
        d["cancelled"] = j["origin"]
    elif m.op == "reroute":
        offer = propose(d, actor, m.version, m.tag)
        require(
            offer and offer["assignments"] == m.assignments,
            "Route changed. Review it again.",
        )
        j.update(status="IN_TRANSIT", slot=offer["assignments"][m.tag])
    elif m.op == "start_return":
        j.update(status="RETURNING")
    else:
        require(actor != j["actor"], "Independent hub receipt required.", 403)
        d["returned"] = True
        release(j)
