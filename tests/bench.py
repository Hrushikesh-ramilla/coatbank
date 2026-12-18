import copy
import platform
import sys
from statistics import median
from time import perf_counter_ns

from coatbank.domain import direct, jacket, pairs, request, sample
from coatbank.solver import solve

print(platform.platform(), sys.version)
for n in (25, 40):
    d = sample("fresh")
    d["r"] = {str(i): request("S", other={"M": 1, "L": 2}) for i in range(n)}
    d["j"] = {str(i): jacket("SML"[i % 3]) for i in range(n - 1)}
    g, _ = solve(d, {})
    old = pairs(d)
    for mode in ("fresh", "warm", "cold", "comparison"):
        times = []
        for _ in range(40):
            data = copy.deepcopy(d)
            j = jacket("L")
            if mode != "comparison":
                data["j"]["new"] = j
            t = perf_counter_ns()
            if mode == "comparison":
                direct(d, j)
            else:
                solve(
                    data,
                    old,
                    None if mode == "fresh" else "new",
                    g if mode == "warm" else None,
                )
            times.append((perf_counter_ns() - t) / 1e6)
        print(
            n,
            n * n,
            mode,
            len(times),
            round(median(times), 4),
            round(sorted(times)[37], 4),
        )
