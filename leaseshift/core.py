"""Work on an integer microsecond grid. A lease always excludes its end."""
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby

SECOND = 1_000_000
LIMIT = 120 * SECOND


@dataclass(frozen=True)
class Lease:
    scope: str
    ip: str
    device: str
    start: int
    end: int
    line: int


@dataclass(frozen=True)
class Event:
    scope: str
    ip: str
    time: int
    line: int


@dataclass(frozen=True)
class Check:
    sensor: int
    reference: int
    error: int


def calibration(checks):
    """Intersect bounds for one constant correction (reference minus sensor)."""
    bounds = None
    for check in checks:
        if check.error < 0:
            raise ValueError("Clock uncertainty must be nonnegative")
        delta = check.reference - check.sensor
        a, b = delta - check.error, delta + check.error
        bounds = (a, b) if bounds is None else (max(a, bounds[0]), min(b, bounds[1]))
    if bounds is not None and bounds[0] > bounds[1]:
        raise ValueError("Clock checks disagree. Split the data into stable clock periods.")
    return bounds


def window(seconds, bounds=None):
    if type(seconds) is not int or not 0 <= seconds <= 120:
        raise ValueError("Clock tolerance must be an integer from 0 to 120 seconds")
    a, b = -seconds * SECOND, seconds * SECOND
    if bounds is not None:
        a, b = max(a, bounds[0]), min(b, bounds[1])
    if a > b:
        raise ValueError("Clock check falls outside the selected tolerance")
    return a, b


class LeaseIndex:
    """Per (scope, IP), record each point where the active leases change."""

    def __init__(self, leases):
        actions = defaultdict(list)
        self.data = {}
        for lease in leases:
            if lease.start >= lease.end:
                raise ValueError("A lease must end after it starts")
            key = (lease.scope, lease.ip)
            actions[key].extend([(lease.start, 1, lease), (lease.end, 0, lease)])
        for key, pairs in actions.items():
            active, points, states = {}, [], []
            pairs.sort(key=lambda pair: (pair[0], pair[1]))
            for t, group in groupby(pairs, key=lambda pair: pair[0]):
                for _, add, lease in group:
                    if add:
                        active[lease.line] = lease
                    else:
                        del active[lease.line]
                if len(active) > 64:
                    raise ValueError("More than 64 simultaneous lease records for one address")
                points.append(t)
                states.append(tuple(active.values()))
            self.data[key] = points, states

    def trace(self, event):
        """Cover [-120s,+120s] exactly, including changes at both extremes."""
        points, states = self.data.get((event.scope, event.ip), ([], []))
        start, stop = event.time - LIMIT, event.time + LIMIT
        i = bisect_right(points, start)
        while start <= stop:
            end = min(stop, points[i] - 1) if i < len(points) else stop
            yield start - event.time, end - event.time, states[i-1] if i else ()
            start = end + 1
            i += 1


def classify(parts, low, high):
    """Every feasible offset counts, including a one-microsecond gap."""
    if not -LIMIT <= low <= high <= LIMIT:
        raise ValueError("Invalid interval")
    candidates, gap, conflict = set(), False, False
    for a, b, active in parts:
        if a > high or b < low:
            continue
        names = {lease.device for lease in active}
        candidates.update(names)
        gap |= not names
        conflict |= len(names) > 1
    if not candidates:
        verdict = "unmatched"
    elif conflict:
        verdict = "conflict"
    elif len(candidates) > 1:
        verdict = "handover"
    elif gap:
        verdict = "partial"
    else:
        verdict = "stable"
    return dict(verdict=verdict, devices=sorted(candidates), gap=gap, conflict=conflict)


def first_change(parts):
    """Closest signed offset where the set of devices differs from that at zero."""
    spans = [(a, b, {lease.device for lease in active}) for a, b, active in parts]
    baseline = next(names for a, b, names in spans if a <= 0 <= b)
    changes = [a if a > 0 else b for a, b, names in spans if names != baseline]
    return min(changes, key=lambda n: (abs(n), n), default=None)
