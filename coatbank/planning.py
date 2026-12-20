"""Read-only counterfactuals and custody checks, using the production solver."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import get_args

from fastapi import HTTPException

from .domain import ID, Confirm, Point, Size, jacket, pairs
from .inventory import differences, inventory
from .solver import solve

OFFER = "~offer"  # Outside the physical ID alphabet.


class Inquiry(Confirm):
    point: Point
    pickup: ID | None = None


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
        elif not movable and any(j["status"] == "RESERVED" for j in compatible):
            why = "Suitable jackets are reserved or in custody."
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
    message_hi = None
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
        options = alternatives.replace(" or ", " या ")
        message_hi = f"{query.point} पर एक जैकेट चाहिए। साइज़ {options} में से कोई एक मदद करेगा। आने से पहले पुष्टि करें। ({stamp})"
    return dict(
        message_hi=message_hi,
        version=base["version"],
        point=query.point,
        before=before,
        after=after,
        message=message,
    )
