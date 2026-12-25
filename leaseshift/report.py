"""Build a portable evidence record. No network or third-party modules."""
import json
from pathlib import Path

from . import __version__
from .core import LeaseIndex, calibration, classify, first_change, window
from .inputs import display


def analyse(leases, events, checks=(), seconds=30, identifiers=False, demo=False, calibrated=False):
    bounds = calibration(checks)
    if calibrated and not checks:
        raise ValueError("Provide clock checks before applying them")
    if bounds:
        window(120, bounds)
    lo, hi = window(seconds, bounds if calibrated else None)
    index = LeaseIndex(leases)
    devices, addresses, scopes, cases = {}, {}, {}, []
    size = 0
    for number, event in enumerate(events, 1):
        parts = list(index.trace(event))
        size += sum(1 + len(active) for _, _, active in parts)
        if size > 120000:
            raise ValueError("Case too dense. Select a smaller event range.")
        source = (event.scope, event.ip)
        ip = event.ip if identifiers or demo else addresses.setdefault(source, f"IP-{len(addresses)+1:03d}")
        scope = event.scope if identifiers or demo else scopes.setdefault(event.scope, f"Net-{len(scopes)+1:02d}")
        evidence, spans = {}, []
        for a, b, active in parts:
            for lease in active:
                key = (lease.scope, lease.device)
                name = lease.device if identifiers or demo else devices.setdefault(key, f"Device {len(devices)+1:02d}")
                evidence[lease.line] = dict(name=name, start=display(lease.start), end=display(lease.end))
            spans.append([a, b, [lease.line for lease in active]])
        verdict = classify(parts, lo, hi)["verdict"]
        cases.append(dict(id=f"E-{number:03d}", line=event.line, time=display(event.time),
                          ip=ip, scope=scope, spans=spans, records=evidence,
                          change=first_change(parts), initial=verdict))
    return dict(version=__version__, demo=demo, identifiers=identifiers, seconds=seconds,
                bounds=bounds, checkCount=len(checks), applied=calibrated,
                checkRanges=[(q.reference-q.sensor-q.error, q.reference-q.sensor+q.error)
                             for q in checks],
                leaseCount=len(leases), cases=cases)


def render(report):
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    for token, suffix in [("__CSS__", "css"), ("__JS__", "js")]:
        asset = Path(__file__).with_name("report." + suffix)
        template = template.replace(token, asset.read_text(encoding="utf-8"))
    payload = json.dumps(report, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return template.replace("__LEASESHIFT_PAYLOAD__", payload)
