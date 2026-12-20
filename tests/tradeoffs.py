"""Audit final outcomes and cost across every actual planning step."""

from itertools import product
import json
import random
import sys
import math
from collections import Counter
from pathlib import Path
from tests.size_study import make_solver, TYPES, SIZES, direct
from coatbank.domain import pairs


def compare(prefs, sizes, scarce=False):
    step = make_solver(prefs)
    assigned = {}
    old = {}
    seen = set()
    removed = Counter()
    for n, size in enumerate(sizes):
        options = [
            (i >= 2, len(p) if scarce else 0, p.index(size), i)
            for i, p in enumerate(prefs)
            if i not in assigned and size in p
        ]
        if options:
            assigned[min(options)[-1]] = size
        drive = step(size)
        current = pairs(drive)
        removed.update(int(slot[1:]) for _, slot in old.items() - current.items())
        old = current
        seen.update(int(slot[1:]) for slot in current.values())
    actual = {int(s[1:]): drive["j"][k]["size"] for k, s in current.items()}
    assert len(assigned) == direct(prefs, sizes, scarce)
    return assigned, actual, seen, removed


def summarize(drives):
    hist = []
    a = Counter()
    for prefs, sizes in drives:
        direct_plan, plan, seen, removed = compare(prefs, sizes)
        high = {0, 1}
        std = set(range(2, len(prefs)))
        hist.extend(removed[i] for i in range(len(prefs)))
        a.update(
            drives=1,
            requests=len(prefs),
            removed=sum(removed.values()),
            repeated=sum(v > 1 for v in removed.values()),
            std_gained=len((plan.keys() - direct_plan.keys()) & std),
            std_lost=len((direct_plan.keys() - plan.keys()) & std),
            never_std=len(std - seen),
            never_high=len(high - seen),
            no_compatible_supply=sum(not set(p).intersection(sizes) for p in prefs),
        )
        for key, pairs_ in [
            ("app", plan),
            ("direct", direct_plan),
            ("fewest", compare(prefs, sizes, True)[0]),
        ]:
            a[key + "_matched"] += len(pairs_)
            a[key + "_preferred"] += sum(prefs[i][0] == s for i, s in pairs_.items())
            a[key + "_high_wait"] += len(high - pairs_.keys())
            a[key + "_std_wait"] += len(std - pairs_.keys())
    return dict(a, p95=sorted(hist)[math.ceil(len(hist) * 0.95) - 1], maximum=max(hist))


def run():
    rng = random.Random(20261220)
    report = {
        "small": summarize(product(product(TYPES, repeat=3), product(SIZES, repeat=3))),
        "large": summarize(
            (rng.choices(TYPES, k=25), rng.choices(SIZES, k=25)) for _ in range(100)
        ),
    }
    a, b, _, _ = compare(["SM", "S", "M"], "SML")
    report["example"] = dict(direct=a, app=b)
    file = Path("web/src/tradeoffs.json")
    body = json.dumps(report, indent=2) + "\n"
    print(body)
    if "--check" in sys.argv:
        assert file.read_text() == body
    else:
        file.write_text(body)


if __name__ == "__main__":
    run()
