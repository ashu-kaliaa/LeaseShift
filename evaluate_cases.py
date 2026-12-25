"""Controlled stress test around a lease handover. Run from the repository root."""
from collections import Counter
from random import Random

from leaseshift.core import Event, Lease, LeaseIndex, SECOND, classify, window

N = 1000
SEED = 327
IP = "192.0.2.42"


def experiment():
    # Separate hypothetical incidents. Each has its own clock offset and checks.
    index = LeaseIndex([Lease("Campus", IP, "A", -600 * SECOND, 0, 2),
                        Lease("Campus", IP, "B", 0, 600 * SECOND, 3)])
    totals = {k: Counter() for k in ("Exact time", "30-second allowance", "With reference check")}
    rng = Random(SEED)
    for n in range(N):
        real = rng.randint(-60000, 60000) * 1000
        correction = rng.randint(-30000, 30000) * 1000
        sensor = real - correction
        measured = correction + rng.randint(-2000, 2000) * 1000
        truth = "A" if real < 0 else "B"
        trace = list(index.trace(Event("Campus", IP, sensor, n+1)))
        intervals = [window(0), window(30),
                     window(30, (measured-2*SECOND, measured+2*SECOND))]
        for method, limits in zip(totals, intervals):
            result = classify(trace, *limits)
            if result["verdict"] != "stable":
                totals[method]["review"] += 1
            elif result["devices"] == [truth]:
                totals[method]["correct"] += 1
            else:
                totals[method]["wrong"] += 1
    return totals


if __name__ == "__main__":
    print(f"{N} synthetic handovers, seed {SEED}")
    print(f"{'Method':<25} {'Correct':>9} {'Wrong':>8} {'Review':>8}")
    for method, row in experiment().items():
        assert sum(row.values()) == N
        print(f"{method:<25} {row['correct']:9d} {row['wrong']:8d} {row['review']:8d}")
