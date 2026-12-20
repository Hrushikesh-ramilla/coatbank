"""Read-only counterfactuals and custody checks, using the production solver."""

from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import get_args

from fastapi import HTTPException

from .domain import Confirm, ID, Point, Size, jacket, pairs
from .solver import solve
from .inventory import inventory

OFFER = "~offer"  # Outside the physical ID alphabet.


class Inquiry(Confirm):
    point: Point
    pickup: ID | None = None


def differences(base, proposed, first):
    old, new = pairs(base), pairs(proposed)
    previous = {v: k for k, v in old.items()}
    moves = {k: s for k, s in new.items() if old.get(k) != s}
    chain = []
    while moves:
        tag = first if first in moves else next(iter(moves))
        s = moves.pop(tag)
        chain.append(
            dict(tag=tag, size=proposed["j"][tag]["size"], slot=s, prior=old.get(tag))
        )
        first = previous.get(s)
    covered = set(new.values()) - set(old.values())
    waiting = set(old.values()) - set(new.values())
    delta = Counter(proposed["r"][s]["priority"] for s in covered)
    delta.subtract(base["r"][s]["priority"] for s in waiting)
    return dict(
        gain=len(new) - len(old),
        changed=len(old.items() - new.items()),
        urgency={p: delta[p] for p in ("Critical", "High", "Standard")},
        covered=sorted(covered),
        waiting=sorted(waiting),
        moves=chain,
        assignments=new,
    )


def shortages(d):
    current = pairs(d)
    result = {}
    for s, r in d["r"].items():
        if s in current.values():
            continue
        compatible = [j for j in d["j"].values() if j["size"] in r["fit"]]
        movable = [j for j in compatible if j["status"] == "PLANNED"]
        if not compatible:
            why = "No jacket here fits."
        elif not movable:
            why = "All suitable jackets have left the hub."
        elif len(compatible) == 1:
            why = f"The only {movable[0]['size']} is assigned to {movable[0]['slot']}."
        else:
            why = "All suitable jackets are already committed or assigned."
        result[s] = why
    return result


def offers(base, point):
    prior = {k: j["slot"] for k, j in base["j"].items() if j["status"] == "PLANNED"}
    rows = []
    for size in get_args(Size):
        trial = deepcopy(base)
        trial["j"][OFFER] = jacket(size, point)
        trial.setdefault("stock", {k: j["size"] for k, j in base["j"].items()})[
            OFFER
        ] = size
        solve(trial, prior, OFFER)
        inventory(trial, base)
        rows.append(dict(size=size, **differences(base, trial, OFFER)))
    return rows


def advice(base, query):
    if query.version != base["version"]:
        raise HTTPException(409, "The drive changed. Refresh the packing list.")
    inventory(base)
    before = offers(base, query.point)
    after = None
    if query.pickup:
        locked = deepcopy(base)
        coat = locked["j"].get(query.pickup)
        if not coat or coat["status"] != "PLANNED":
            raise HTTPException(409, "Pickup no longer available.")
        coat["status"] = "IN_TRANSIT"
        after = offers(locked, query.point)
    useful = [x["size"] for x in before if x["gain"] > 0]
    message = None
    if useful:
        alternatives = (
            ", ".join(useful[:-1]) + " or " + useful[-1]
            if len(useful) > 1
            else useful[0]
        )
        stamp = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime(
            "%d %b, %H:%M IST"
        )
        message = f"One jacket needed at {query.point}. {alternatives} would help. Please confirm before coming. ({stamp})"
    return dict(
        version=base["version"],
        point=query.point,
        before=before,
        after=after,
        message=message,
    )
