from copy import deepcopy
from time import perf_counter
from typing import Annotated, Literal, Union

from fastapi import HTTPException
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    model_validator,
)

from .solver import LOCKED, solve
from .inventory import inventory

POINTS = {
    "Kashmere Gate": 0,
    "Civil Lines": 3,
    "Yamuna Shelter": 6,
    "Karol Bagh": 9,
    "Nizamuddin Shelter": 13,
}
Size = Literal["XS", "S", "M", "L", "XL", "XXL"]
Point = Literal[
    "Kashmere Gate", "Civil Lines", "Yamuna Shelter", "Karol Bagh", "Nizamuddin Shelter"
]
ID = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9-]{1,20}$"
    ),
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Confirm(Input):
    version: int = Field(ge=0)


class Donate(Confirm):
    op: Literal["donate"]
    tag: ID
    size: Size
    point: Point


class RequestSlot(Confirm):
    op: Literal["request"]
    slot: ID
    preferred: Size
    alternate: list[Size] = []
    fallback: list[Size] = []
    point: Point
    priority: Literal["Critical", "High", "Standard"] = "Standard"

    @model_validator(mode="after")
    def unique(self):
        sizes = [self.preferred, *self.alternate, *self.fallback]
        if len(set(sizes)) != len(sizes):
            raise ValueError("Choose each size once")
        self.alternate.sort()
        self.fallback.sort()
        return self


class Escalate(Confirm):
    op: Literal["escalate"]
    slot: ID


class Move(Input):
    op: Literal["claim", "deliver"]
    tag: ID
    slot: ID


class Reset(Confirm):
    op: Literal["reset"]


Action = Annotated[
    Union[Donate, RequestSlot, Escalate, Move, Reset], Field(discriminator="op")
]
validate = TypeAdapter(Action)


def jacket(size, point="Kashmere Gate", slot=None, status="AVAILABLE"):
    return dict(size=size, point=point, km=POINTS[point], slot=slot, status=status)


def request(size, priority="Standard", point="Kashmere Gate", other=None):
    return dict(
        preferred=size,
        priority=priority,
        fit={size: 0, **(other or {})},
        point=point,
        km=POINTS[point],
    )


def sample(name):
    d = dict(j={}, r={}, bounds=[500, 100], version=0, transactions=0)
    if name == "three":
        d["r"] = {
            "A": request("S", "High", other={"M": 1}),
            "B": request("M", "High", other={"L": 1}),
            "C": request("S"),
        }
        d["j"] = {"CB-001": jacket("S"), "CB-002": jacket("M")}
    if name in ("delhi", "two"):
        for i in range(1, 26 if name == "delhi" else 5):
            point = list(POINTS)[(i - 1) % 5]
            size = ["M", "S", "L", "XL"][(i - 1) % 4]
            slot = f"R{i:02}"
            d["r"][slot] = request(size, "High" if i <= 4 else "Standard", point)
            if i <= 20:
                locked = name == "delhi" and i <= 2
                d["j"][f"CB-{i:03}"] = jacket(
                    size,
                    point,
                    slot if locked else None,
                    ("IN_TRANSIT" if i == 1 else "DELIVERED")
                    if locked
                    else "AVAILABLE",
                )
        if name == "delhi":
            # Each waiting request prefers XXL but explicitly accepts one other size.
            for i in range(21, 26):
                r = d["r"][f"R{i}"]
                r.update(
                    point="Nizamuddin Shelter",
                    km=13,
                    fit={"XXL": 0, r["preferred"]: 1},
                    preferred="XXL",
                )
    solve(d, {})
    return d


def pairs(d):
    return {k: j["slot"] for k, j in d["j"].items() if j["slot"]}


def direct(d, new):
    old = pairs(d)
    taken = set(old.values())
    dest = next(
        (s for s, r in d["r"].items() if s not in taken and new["size"] in r["fit"]),
        None,
    )
    return len(old) + int(dest is not None)


def conflict(d, m):
    if not isinstance(m, Move):
        return
    j = d["j"].get(m.tag)
    r = d["r"].get(m.slot)
    if not j or not r:
        raise HTTPException(422, "Unknown tag or request")
    if m.op == "deliver":
        if j["status"] != "IN_TRANSIT" or j["slot"] != m.slot:
            raise HTTPException(409, "Delivery needs the same in-transit destination.")
    elif j["status"] in LOCKED or (j["slot"] and j["slot"] != m.slot):
        alt = next(
            (
                dict(tag=k, slot=v["slot"], size=v["size"])
                for k, v in d["j"].items()
                if k != m.tag and v["status"] == "PLANNED"
            ),
            None,
        )
        raise HTTPException(
            409, dict(message="Already taken or reassigned.", alternative=alt)
        )
    elif j["size"] not in r["fit"] or (not j["slot"] and m.slot in pairs(d).values()):
        raise HTTPException(409, "This request cannot take that jacket.")


def apply(name, base, m, actor, cache=None):
    inventory(base)
    d = deepcopy(base)
    d.setdefault("stock", {k: j["size"] for k, j in base["j"].items()})
    conflict(d, m)
    if isinstance(m, Confirm) and m.version != base["version"]:
        raise HTTPException(409, "The drive changed. Review the updated preview.")
    addition = None
    comparison = {}
    if isinstance(m, Donate):
        if m.tag in d["j"]:
            raise HTTPException(409, "Tag already recorded. Check the physical tag.")
        new = jacket(m.size, m.point)
        t = perf_counter()
        comparison["direct"] = direct(base, new)
        comparison["comparison_ms"] = round((perf_counter() - t) * 1000, 3)
        addition = m.tag
        d["j"][m.tag] = new
        d["stock"][m.tag] = m.size
    elif isinstance(m, RequestSlot):
        if m.slot in d["r"]:
            raise HTTPException(409, "Choose a new request ID.")
        d["r"][m.slot] = request(
            m.preferred,
            m.priority,
            m.point,
            {**dict.fromkeys(m.alternate, 1), **dict.fromkeys(m.fallback, 2)},
        )
    elif isinstance(m, Escalate):
        if m.slot not in d["r"] or m.slot in pairs(d).values():
            raise HTTPException(409, "Choose a waiting request.")
        d["r"][m.slot]["priority"] = "Critical"
    elif isinstance(m, Move):
        d["j"][m.tag].update(
            slot=m.slot,
            status="IN_TRANSIT" if m.op == "claim" else "DELIVERED",
            actor=actor,
        )
    else:
        d = sample(name)
        d["stock"] = {k: j["size"] for k, j in d["j"].items()}
    if len(d["j"]) > 1200 or len(d["r"]) > 1200:
        raise HTTPException(
            413, "A drive supports at most 1,200 jackets and 1,200 requests."
        )
    prior = {k: j["slot"] for k, j in d["j"].items() if j["status"] == "PLANNED"}
    graph, metrics = solve(d, prior, addition, cache)
    inventory(d, None if isinstance(m, Reset) else base)
    changes = len(pairs(base).items() - pairs(d).items())
    result = dict(
        op=m.op,
        tag=getattr(m, "tag", None),
        slot=getattr(m, "slot", None),
        version=base["version"] + 1,
        changed=changes,
        matched=len(pairs(d)),
        **comparison,
    )
    d.update(
        version=result["version"], transactions=base["transactions"] + 1, last=result
    )
    return d, graph, metrics
