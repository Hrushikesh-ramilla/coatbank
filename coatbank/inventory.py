from collections import Counter
from .solver import LOCKED

HELD = {"DIVERTED", "RETURNING"}


def inventory(d, before=None):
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
            if j["status"] in LOCKED:
                allowed = {j["status"], "DELIVERED"}
                if new["status"] not in allowed or new["slot"] != j["slot"]:
                    raise ValueError("Protected destination changed")
    hub = counts["AVAILABLE"] + counts["PLANNED"]
    carried = counts["IN_TRANSIT"] + sum(counts[s] for s in HELD)
    if hub + carried + counts["DELIVERED"] != len(tags):
        raise ValueError("Unbalanced custody")
    return dict(
        total=len(tags), hub=hub, carried=carried, delivered=counts["DELIVERED"]
    )
