"""Recreate the supplied size experiment through real CoatBank donation actions."""

import json
import random
import sys
from itertools import permutations, product
from pathlib import Path

from coatbank.domain import Donate, apply, pairs, request, sample
from tests.test_solver import oracle, score

TYPES = ("S", "M", "L", "SM", "ML")
SIZES = "SML"
FILE = Path("web/src/study.json")


def make_solver(prefs):
    drive = sample("fresh")
    drive["r"] = {
        f"R{i:02}": request(
            p[0], "High" if i < 2 else "Standard", other={s: 1 for s in p[1:]}
        )
        for i, p in enumerate(prefs)
    }
    graph = None

    def step(size):
        nonlocal drive, graph
        version = drive["version"]
        action = Donate(
            op="donate",
            version=version,
            size=size,
            tag=f"J{version}",
            point="Kashmere Gate",
        )
        drive, graph, _ = apply("fresh", drive, action, "study", graph)
        return drive

    return step


def direct(prefs, arrivals, scarce):
    free = set(range(len(prefs)))
    for size in arrivals:
        choices = [i for i in free if size in prefs[i]]
        if choices:
            free.remove(
                min(
                    choices,
                    key=lambda i: (
                        i >= 2,
                        len(prefs[i]) if scarce else 0,
                        prefs[i].index(size),
                        i,
                    ),
                )
            )
    return len(prefs) - len(free)


def budgets(d, old):
    # Independently enumerate plans from the exact same two-jacket starting point.
    rows = [
        [None] + [s for s, r in d["r"].items() if j["size"] in r["fit"]]
        for j in d["j"].values()
    ]
    best = [0, 0, 0]
    for selection in product(*rows):
        plan = {k: s for k, s in zip(d["j"], selection) if s is not None}
        if len(set(plan.values())) != len(plan):
            continue
        removed = len(old.items() - plan.items())
        for cap in range(removed, 3):
            best[cap] = max(best[cap], len(plan))
    return best


def measure(prefs, arrivals, exhaust=True):
    step = make_solver(prefs)
    prev = {}
    for i, size in enumerate(arrivals):
        d = step(size)
        plan = pairs(d)
        if exhaust:
            assert score(d, plan, prev) == oracle(d, prev)
        if i == len(arrivals) - 1:
            break
        prev = plan
    results = [direct(prefs, arrivals, False), direct(prefs, arrivals, True)]
    if exhaust:
        frozen, one, full = budgets(d, prev)
        assert full == len(plan)
        results.extend((frozen, one))
    return len(plan), results


def count(drives, exhaust):
    rows = [dict(wins=0, ties=0, losses=0, extra=0) for _ in range(4 if exhaust else 2)]
    n = 0
    for prefs, arrivals in drives:
        actual, comparisons = measure(prefs, arrivals, exhaust)
        for row, base in zip(rows, comparisons):
            diff = actual - base
            row["wins" if diff > 0 else "losses" if diff < 0 else "ties"] += 1
            row["extra"] += diff
        n += 1
    return dict(drives=n, rows=rows)


def run():
    orders = []
    for order in permutations(SIZES):
        actual, base = measure(("SM", "ML", "S"), order)
        orders.append(
            dict(order="".join(order), direct=base[0], scarce=base[1], app=actual)
        )
    small = count(product(product(TYPES, repeat=3), product(SIZES, repeat=3)), True)
    seed = 20261220
    rng = random.Random(seed)
    large = count(
        ((rng.choices(TYPES, k=25), rng.choices(SIZES, k=25)) for _ in range(100)),
        False,
    )
    return dict(orders=orders, small=small, large=large, seed=seed)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    report = run()
    print(json.dumps(report))
    if "--check" in sys.argv:
        assert json.loads(FILE.read_text()) == report, (
            "Regenerate study.json and review the new results"
        )
    else:
        FILE.write_text(json.dumps(report, indent=2) + "\n")
