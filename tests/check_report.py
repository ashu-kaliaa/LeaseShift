"""Optional Node integration test. Run with python3 tests/check_report.py."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from leaseshift.inputs import load_events, load_leases, load_checks
from leaseshift.report import analyse, render
from leaseshift.core import classify, LeaseIndex, window, calibration

base = ROOT/"examples"
leases = load_leases(base/"leases.csv")
events = load_events(base/"events.csv")
checks = load_checks(base/"checks.csv")
data = analyse(leases, events, checks, demo=True)
html = render(data)
index = LeaseIndex(leases)
traces = [list(index.trace(event)) for event in events]
expected = []
for checked in (False, True):
    for seconds in range(121):
        try:
            limits = window(seconds, calibration(checks) if checked else None)
            answers = [classify(t, *limits) for t in traces]
        except ValueError:
            answers = None
        expected.append([checked, seconds, answers])
subprocess.run(["node", str(ROOT/"tests/report_harness.cjs")], check=True,
               input=json.dumps({"html":html,"expected":expected}),text=True)
