"""Strict local import for normalised DHCP intervals, Zeek JSON lines and clock checks."""
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import ipaddress
import json
from pathlib import Path
import re

from .core import Check, Event, Lease, SECOND

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MAX_BYTES = 16 * 1024 * 1024
MAX_EVENTS = 5000
ISO = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)")


def stamp(text):
    if not ISO.fullmatch(text):
        raise ValueError("Use ISO time with Z or an explicit UTC offset, up to 6 decimals")
    if text[-1] != "Z" and (int(text[-5:-3]) > 23 or int(text[-2:]) > 59):
        raise ValueError("Invalid UTC offset")
    delta = datetime.fromisoformat(text.replace("Z", "+00:00")) - EPOCH
    return (delta.days * 86400 + delta.seconds) * SECOND + delta.microseconds


def display(t):
    return (EPOCH + timedelta(microseconds=t)).isoformat().replace("+00:00", "Z")


def zeek_time(number):
    if isinstance(number, str) and "T" in number:
        return stamp(number)
    value = Decimal(str(number))
    if not value.is_finite() or not 0 <= value <= 253402300799:
        raise ValueError("Expected an epoch timestamp")
    if value.as_tuple().exponent < -6:
        raise ValueError("Sub-microsecond timestamp. Normalise to microseconds first")
    return int(value * SECOND)


def label(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 96 or not text.isprintable():
        raise ValueError("Invalid device or scope label")
    return text.strip()


def address(ip):
    if not isinstance(ip, str) or "%" in ip:
        raise ValueError("Expected a plain IP address")
    return str(ipaddress.ip_address(ip.strip()))


def read_path(path):
    if Path(path).stat().st_size > MAX_BYTES:
        raise ValueError("Input exceeds 16 MiB. Select a smaller case.")
    return Path(path).open("r", newline="", encoding="utf-8-sig")


def rows(path, fields, convert, limit=100000):
    result = []
    with read_path(path) as stream:
        table = csv.DictReader(stream, strict=True)
        if sorted(table.fieldnames or []) != sorted(fields.split()):
            raise ValueError(f"{Path(path).name} needs these exact columns: {fields}")
        for row in table:
            if None in row or None in row.values():
                raise ValueError(f"Incorrect column count at line {table.line_num}")
            try:
                result.append(convert(row, table.line_num))
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"{Path(path).name}, line {table.line_num}: {exc}") from exc
            if len(result) > limit:
                raise ValueError(f"Limit of {limit} records exceeded")
    if not result:
        raise ValueError(f"Empty input: {Path(path).name}")
    return result


def load_leases(path):
    def convert(row, line):
        start, end = stamp(row["start"]), stamp(row["end"])
        if start >= end:
            raise ValueError("Lease end must follow its start")
        return Lease(label(row["scope"]), address(row["ip"]), label(row["device"]), start, end, line)
    return rows(path, "scope ip device start end", convert)


def load_checks(path):
    def convert(row, _):
        err = int(row["error_ms"])
        if not 0 <= err <= 120000:
            raise ValueError("error_ms must be between 0 and 120000")
        return Check(stamp(row["sensor_time"]), stamp(row["reference_time"]), err * 1000)
    return rows(path, "sensor_time reference_time error_ms", convert, 1000)


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def load_events(path, scope=None):
    if Path(path).suffix.lower() == ".csv":
        def convert(row, line):
            return Event(label(row["scope"]), address(row["ip"]), stamp(row["time"]), line)
        return rows(path, "scope ip time", convert, MAX_EVENTS)
    if scope is None:
        raise ValueError("A Zeek input needs --scope matching the lease network")
    scope = label(scope)
    events = []
    with read_path(path) as stream:
        for i, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                data = json.loads(line, parse_float=Decimal, object_pairs_hook=unique_keys)
                events.append(Event(scope, address(data["id.orig_h"]), zeek_time(data["ts"]), i))
            except (KeyError, ValueError, TypeError, InvalidOperation, OverflowError, RecursionError) as exc:
                raise ValueError(f"Invalid Zeek JSON at line {i}. Check ts and id.orig_h.") from exc
            if len(events) > MAX_EVENTS:
                raise ValueError("Select at most 5,000 events")
    if not events:
        raise ValueError("No events found")
    return events
