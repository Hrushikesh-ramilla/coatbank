import random

from coatbank.domain import (
    Donate,
    Escalate,
    Move,
    apply,
    jacket,
    pairs,
    request,
    sample,
)
from coatbank.solver import Graph, solve


def score(d, p, old):
    priority = [d["r"][s]["priority"] for s in p.values()]
    fit = sum(d["r"][s]["fit"][d["j"][k]["size"]] for k, s in p.items())
    dist = sum(abs(d["r"][s]["km"] - d["j"][k]["km"]) for k, s in p.items())
    return (
        -len(p),
        *(-priority.count(x) for x in ("Critical", "High", "Standard")),
        fit,
        dist,
        len(old.items() - p.items()),
    )


def oracle(d, old):
    tags = list(d["j"])

    def visit(i, p):
        if i == len(tags):
            return score(d, p, old)
        k = tags[i]
        best = visit(i + 1, p)
        for s, r in d["r"].items():
            if s not in p.values() and d["j"][k]["size"] in r["fit"]:
                best = min(best, visit(i + 1, {**p, k: s}))
        return best

    return visit(0, {})


def test_oracle():
    rng = random.Random(20261217)
    modes = dict(warm=0, cold=0, fresh=0)
    for seq in range(1000):
        d = sample("fresh")
        if seq % 2:
            d["bounds"] = [5, 3]
        for i in range(rng.randint(2, 5)):
            fit = {s: rng.randint(1, 2) for s in "SML" if rng.random() < 0.5}
            pref = rng.choice("SML")
            fit[pref] = 0
            d["r"][str(i)] = dict(
                fit=fit,
                km=rng.randrange(4),
                priority="Standard"
                if i == 0
                else rng.choice(["Standard", "High", "Critical"]),
            )
        g, _ = solve(d, {})
        for i in range(6):
            old = pairs(d)
            k = str(i)
            if i == 3:
                d["r"]["0"]["priority"] = "Critical"
                k = None
            else:
                d["j"][k] = dict(jacket(rng.choice("SMLX")), km=rng.randrange(4))
            g, m = solve(d, old, k, g)
            modes[m["mode"]] += 1
            assert g.check() == pairs(d)
            if k:
                assert m["searches"] <= 2
            assert score(d, pairs(d), old) == oracle(d, old), (seq, i)
            if i == 3:
                g = None
    print("seed 20261217, 1000 sequences, 500 tight", modes)
    assert modes == dict(warm=4000, cold=1000, fresh=1000)


def donate(d, x):
    return apply(
        "three",
        d,
        Donate(
            op="donate", tag="NEW", size=x, point="Kashmere Gate", version=d["version"]
        ),
        "actor",
    )[0]


def test_opening():
    d = sample("three")
    a = donate(d, "L")
    assert pairs(a) == {"CB-001": "C", "CB-002": "A", "NEW": "B"}
    assert (a["last"]["direct"], a["last"]["changed"]) == (2, 2)
    assert donate(d, "S")["last"]["direct"] == 3
    assert donate(d, "S")["last"]["changed"] == 0
    assert pairs(donate(d, "XL")) == pairs(d)
    d = apply("three", d, Move(op="claim", tag="CB-001", slot="A"), "a")[0]
    assert pairs(donate(d, "L")) == pairs(d)


def test_delhi():
    d = sample("delhi")
    p = apply("delhi", d, Escalate(op="escalate", slot="R21", version=0), "a")[0]
    assert (
        len(pairs(p)) == 20 and "R21" in pairs(p).values() and p["last"]["changed"] == 1
    )
    assert all(p["j"][k] == d["j"][k] for k in ("CB-001", "CB-002"))


def test_loop_and_replacement():
    d = sample("fresh")
    d["j"] = {"a": jacket("M", slot="A", status="PLANNED")}
    d["r"] = {"A": request("S", "Critical", other={"M": 1}), "B": request("M")}
    assert pairs(donate(d, "S")) == {"a": "B", "NEW": "A"}
    del d["r"]["B"]
    assert pairs(donate(d, "S")) == {"NEW": "A"}
    d["r"]["A"]["km"] = 101
    d["j"]["a"]["km"] = 101
    p = donate(d, "S")
    assert pairs(p) == {"NEW": "A"} and p["bounds"] == [500, 101]


def test_short_hops_and_tied_restart():
    d = sample("fresh")
    d["r"] = {s: request("M") for s in "ABC"}
    d["j"] = {k: jacket("M", slot=s, status="PLANNED") for k, s in zip("ab", "BA")}
    g = Graph(d, 0, {}).install(pairs(d))
    assert any(
        a.reverse and a.kind == "pair" and a.cap and a.cost == 0
        for adj in g.g.values()
        for a in adj
    )
    assert pairs(donate(d, "XL")) == pairs(d)
    assert pairs(donate(d, "M")) == {**pairs(d), "NEW": "C"}


def test_priority_chain():
    d = sample("fresh")
    d["j"] = {str(i): jacket(str(i)) for i in range(51)}
    d["r"] = {
        str(i): request(str(i), "Critical" if i else "High", other={str(i - 1): 2})
        for i in range(52)
    }
    solve(d, {})
    assert set(pairs(d).values()) == set(d["r"]) - {"0"}
