from collections import Counter

from .solver import HELD, LOCKED


def inventory(d, before=None, cancelled=None):
    """Reconcile the intake register against physical tags and destinations."""
    tags = {k: j["size"] for k, j in d["j"].items()}
    if tags != d.get("stock", tags):
        raise ValueError("Intake register mismatch")
    covered = set()
    counts = Counter()
    for k, j in d["j"].items():
        state, slot = j["status"], j["slot"]
        if state in LOCKED | {"PLANNED"}:
            if (
                slot in covered
                or slot not in d["r"]
                or j["size"] not in d["r"][slot]["fit"]
            ):
                raise ValueError("Duplicate or incompatible destination")
            covered.add(slot)
        elif state not in HELD | {"AVAILABLE"} or slot is not None:
            raise ValueError("Invalid custody")
        if state in HELD and not j.get("actor"):
            raise ValueError("Missing carrier")
        counts[state] += 1
    if before:
        for k, j in before["j"].items():
            new = d["j"].get(k)
            if not new or new["size"] != j["size"] or j["point"] != new["point"]:
                raise ValueError("Tag lost or altered")
            if j["status"] == "RESERVED":
                if new["status"] == "IN_TRANSIT" and (
                    new["slot"] != j["slot"] or new.get("actor") != j["actor"]
                ):
                    raise ValueError("Pickup changed")
                if new["status"] == "DELIVERED":
                    raise ValueError("Pickup required")
            elif k in (cancelled or set()):
                if (
                    j["status"] != "IN_TRANSIT"
                    or new["status"] != "DIVERTED"
                    or new.get("actor") != j.get("actor")
                    or j["slot"] in d["r"]
                ):
                    raise ValueError("Invalid cancellation")
            elif j["status"] in LOCKED:
                allowed = {j["status"], "DELIVERED"}
                if new["status"] not in allowed or new["slot"] != j["slot"]:
                    raise ValueError("Protected destination changed")
    hub = counts["RESERVED"] + counts["AVAILABLE"] + counts["PLANNED"]
    carried = counts["IN_TRANSIT"] + sum(counts[s] for s in HELD)
    if hub + carried + counts["DELIVERED"] != len(tags):
        raise ValueError("Unbalanced custody")
    return dict(
        total=len(tags), hub=hub, carried=carried, delivered=counts["DELIVERED"]
    )


def pairs(d):
    return {k: j["slot"] for k, j in d["j"].items() if j["slot"]}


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
