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

from .roles import CARGO, CARRIER, VOL, HUB
from .custody import transfer, resize, pickup, reserve, handover, history, require
from .inventory import inventory, pairs
from .solver import HELD, LOCKED, solve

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


class Need(Confirm):
    op: Literal["need"]
    slot: ID
    count: int = Field(ge=0, le=1200)


class Pickup(Confirm):
    op: Literal["pickup", "expire"]
    tag: ID
    lease: str = Field(min_length=32, max_length=32)


class Report(Confirm):
    op: Literal["report", "reconcile"]
    tag: ID
    tags: list[ID] = Field(default_factory=list, max_length=1200)


class Bundle(Confirm):
    op: Literal["bundle"]
    items: dict[ID, Size] = Field(min_length=1, max_length=25)
    point: Point

    @model_validator(mode="before")
    @classmethod
    def unique_tags(cls, v):
        if (
            isinstance(v, dict)
            and isinstance(v.get("items"), dict)
            and len({str(k).strip().upper() for k in v["items"]}) != len(v["items"])
        ):
            raise ValueError("Duplicate tags")
        return v


class RequestSlot(Confirm):
    count: int = Field(default=1, ge=1, le=1200)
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


class Transfer(Confirm):
    op: Literal["cancel_stop", "start_return", "receive"]
    tag: ID


class Reroute(Confirm):
    op: Literal["reroute"]
    tag: ID
    assignments: dict[str, str] = Field(max_length=1200)


class Reset(Confirm):
    op: Literal["reset"]


Action = Annotated[
    Union[
        Donate,
        RequestSlot,
        Escalate,
        Move,
        Reset,
        Transfer,
        Reroute,
        Need,
        Pickup,
        Report,
        Bundle,
    ],
    Field(discriminator="op"),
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
    if name in ("three", "rescue"):
        d["r"] = {
            "A": request("S", "High", other={"M": 1}),
            "B": request("M", "High", other={"L": 1}),
            "C": request("S"),
        }
        d["j"] = {"CB-001": jacket("S"), "CB-002": jacket("M")}
    if name == "rescue":
        d["r"]["B"] = request("M", "High", "Civil Lines", {"L": 1})
        d["r"]["D"] = request("L", point="Yamuna Shelter")
        d["j"][CARGO] = dict(jacket("L", slot="D", status="IN_TRANSIT"), actor=CARRIER)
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
        if name == "delhi":
            d["j"]["CB-001"]["actor"] = VOL
    solve(d, {})
    return d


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
    if j and j["status"] in HELD:
        raise HTTPException(409, "Jacket is still with the carrier.")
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
    if name == "rescue" and isinstance(m, (Donate, RequestSlot, Escalate)):
        raise HTTPException(403, "This sample only handles pickups and cancellations.")
    if isinstance(m, (Transfer, Reroute)):
        transfer(d, m, actor)
    elif isinstance(m, Need):
        resize(d, m.slot, m.count, actor)
    elif isinstance(m, Pickup):
        pickup(d, m, actor)
    elif isinstance(m, Report):
        handover(d, m, actor)
    elif isinstance(m, Bundle):
        for k, size in m.items.items():
            require(k not in d["j"], "Tag already recorded.")
            d["j"][k] = jacket(size, m.point)
            d["stock"][k] = size
    elif isinstance(m, Donate):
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
        if m.slot in d["r"] or any(r.get("group") == m.slot for r in d["r"].values()):
            raise HTTPException(409, "Choose a new request ID.")
        d["r"][m.slot] = request(
            m.preferred,
            m.priority,
            m.point,
            {**dict.fromkeys(m.alternate, 1), **dict.fromkeys(m.fallback, 2)},
        )
        if m.count > 1:
            resize(d, m.slot, m.count, HUB)
            d.pop("change", None)
    elif isinstance(m, Escalate):
        if m.slot not in d["r"] or m.slot in pairs(d).values():
            raise HTTPException(409, "Choose a waiting request.")
        d["r"][m.slot]["priority"] = "Critical"
    elif isinstance(m, Move):
        require(m.op == "claim", "Delivery requires two independent reports.", 403)
        reserve(d["j"][m.tag], m.slot, actor)
    else:
        d = sample(name)
        d["stock"] = {k: j["size"] for k, j in d["j"].items()}
    if len(d["j"]) > 1200 or len(d["r"]) > 1200:
        raise HTTPException(
            413, "A drive supports at most 1,200 jackets and 1,200 requests."
        )
    prior = {k: j["slot"] for k, j in d["j"].items() if j["status"] == "PLANNED"}
    graph, metrics = solve(d, prior, addition, cache)
    inventory(
        d,
        None if isinstance(m, Reset) else base,
        set(d["change"]["surplus"]) if m.op in ("cancel_stop", "need") else None,
    )
    if isinstance(m, Reroute) and pairs(d) != m.assignments:
        raise HTTPException(409, "Plan changed. Review it again.")
    if "created_at" in base:
        history(base, d, m, actor)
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
