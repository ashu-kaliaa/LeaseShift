import random
from collections import Counter
import unittest

from leaseshift.core import (
    Check, Event, Lease, LeaseIndex, LIMIT, SECOND, calibration, classify,
    first_change, window
)

IP = "192.0.2.42"


def trace(*records, scope="Campus", ip=IP, t=0):
    return list(LeaseIndex(records).trace(Event(scope, ip, t, 2)))


def row(a, b, device="A", line=2, scope="Campus", ip=IP):
    return Lease(scope, ip, device, a, b, line)


def evaluate(parts, left=-10, right=10):
    return classify(parts, left, right)["verdict"]


class IntervalTests(unittest.TestCase):
    def test_exact_handover(self):
        parts = trace(row(-20, 0), row(0, 20, "B", 3))
        self.assertEqual(classify(parts, 0, 0)["devices"], ["B"])
        self.assertEqual(evaluate(parts, -1, 0), "handover")
        self.assertEqual(first_change(parts), -1)

    def test_same_device_renewal(self):
        parts = trace(row(-20, 2), row(2, 30, "A", 3))
        self.assertEqual(evaluate(parts), "stable")
        self.assertEqual(first_change(parts), -21)

    def test_simultaneous_duplicate_rows(self):
        self.assertEqual(evaluate(trace(row(-20, 20), row(-3, 12, "A", 3))), "stable")

    def test_single_microsecond_overlap(self):
        self.assertEqual(evaluate(trace(row(-20, 1), row(0, 12, "B", 3))), "conflict")

    def test_single_microsecond_gap(self):
        self.assertEqual(evaluate(trace(row(-20, 0), row(1, 30, "A", 3))), "partial")

    def test_unmatched(self):
        self.assertEqual(evaluate(trace()), "unmatched")
        self.assertIsNone(first_change(trace()))

    def test_address_and_scope_are_required(self):
        parts = trace(row(-20, 30, scope="Guest"), row(-50, 30, ip="192.0.2.43"))
        self.assertEqual(evaluate(parts), "unmatched")

    def test_both_gap_and_handover(self):
        result = classify(trace(row(-20, -1), row(2, 20, "B", 3)), -10, 10)
        self.assertTrue(result["gap"])
        self.assertEqual(result["verdict"], "handover")

    def test_both_gap_and_conflict(self):
        result = classify(trace(row(-6, -1), row(-3, 10, "B", 3)), -10, 10)
        self.assertTrue(result["gap"] and result["conflict"])
        self.assertEqual(result["verdict"], "conflict")

    def test_window_extremes(self):
        parts = trace(row(-LIMIT, -LIMIT+1), row(LIMIT, LIMIT+1, "B", 3))
        self.assertEqual(evaluate(parts, -LIMIT, LIMIT), "handover")
        self.assertEqual(first_change(parts), -LIMIT)
        self.assertEqual(evaluate(parts, -LIMIT+1, LIMIT-1), "unmatched")

    def test_lease_validation(self):
        with self.assertRaises(ValueError):
            trace(row(10, 10))

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            evaluate(trace(), 2, -1)

    def test_clock_checks_intersect(self):
        self.assertEqual(calibration([Check(0, 5, 3), Check(0, 7, 3)]), (4, 8))
        self.assertEqual(window(1, (-2*SECOND, -SECOND)), (-SECOND, -SECOND))

    def test_disagreement_stops_analysis(self):
        with self.assertRaises(ValueError):
            calibration([Check(0, 0, 1), Check(0, 3, 1)])
        with self.assertRaises(ValueError):
            window(0, (1, 5))

    def test_invalid_tolerance(self):
        for s in (-1, 121, 1.1):
            with self.assertRaises(ValueError):
                window(s)

    def test_seeded_oracle(self):
        # Independently visit each microsecond in 5,000 short random windows.
        rng = random.Random(374)
        counts = Counter()
        for _ in range(5000):
            records = []
            for n in range(rng.randrange(9)):
                a, b = sorted(rng.sample(range(-40, 41), 2))
                records.append(row(a, b, rng.choice("ABCD"), n+2))
            lo = rng.randrange(-25, 26)
            hi = rng.randrange(lo, 26)
            points = [{r.device for r in records if r.start <= t < r.end}
                      for t in range(lo, hi+1)]
            all_names = sorted(set().union(*points))
            overlap = any(len(p)>1 for p in points)
            missing = set() in points
            if all(len(p)==0 for p in points):
                answer = "unmatched"
            elif overlap:
                answer = "conflict"
            elif all(len(p)==1 and p==points[0] for p in points):
                answer = "stable"
            elif len(all_names)==1:
                answer = "partial"
            else:
                answer = "handover"
            counts[answer] += 1
            parts = trace(*records)
            self.assertEqual(classify(parts, lo, hi), dict(
                verdict=answer, devices=all_names, gap=missing, conflict=overlap))
            def at(t):
                return {r.device for r in records if r.start <= t < r.end}
            ordered = sorted(range(-41, 42), key=lambda t: (abs(t), t))
            baseline = at(0)
            expected = next((t for t in ordered if at(t)!=baseline), None)
            self.assertEqual(first_change(parts), expected)
        self.assertEqual(len(counts), 5)
