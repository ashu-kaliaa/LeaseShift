"""Command line entry point."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

from .inputs import load_leases, load_events, load_checks
from .report import analyse, render


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare event times with DHCP lease evidence offline.")
    parser.add_argument("--leases", type=Path, help="Normalised DHCP lease CSV")
    parser.add_argument("--events", type=Path, help="Event CSV or Zeek conn.log in JSON lines")
    parser.add_argument("--scope", help="Network scope for a Zeek file")
    parser.add_argument("--checks", type=Path, help="Optional reference clock checks CSV")
    parser.add_argument("--apply-checks", action="store_true", help="Start with calibration applied")
    parser.add_argument("--seconds", type=int, default=30, help="Initial relative time tolerance, 0–120")
    parser.add_argument("--identifiers", action="store_true", help="Keep real addresses, scopes and device names")
    parser.add_argument("--out", type=Path, default=Path("LeaseShift.html"))
    parser.add_argument("--json", type=Path, help="Also save the report data in JSON")
    parser.add_argument("--force", action="store_true", help="Allow replacement of existing reports")
    args = parser.parse_args(argv)
    demo = not (args.leases or args.events)
    if demo:
        if args.checks or args.scope or args.identifiers:
            parser.error("Supply both --leases and --events for custom inputs")
        example = Path(__file__).resolve().parent.parent / "examples"
        args.leases, args.events, args.checks = (example / n for n in ("leases.csv", "events.csv", "checks.csv"))
    if not (args.leases and args.events):
        parser.error("Supply both --leases and --events")
    if args.scope and args.events.suffix.lower() == ".csv":
        parser.error("Event CSV already includes a scope per row. Omit --scope")
    if args.out.suffix.lower() != ".html" or (args.json and args.json.suffix.lower() != ".json"):
        parser.error("Choose .html for the report and .json for the optional data file")
    try:
        inputs = [p for p in (args.leases, args.events, args.checks) if p]
        for output in (args.out, args.json):
            if output is None:
                continue
            if output.is_symlink() or any(output.resolve() == i.resolve() or
                                           (output.exists() and output.samefile(i)) for i in inputs):
                raise ValueError("Refusing to replace an input file or follow a symbolic link")
            if output.exists() and not args.force:
                raise ValueError(f"{output} already exists. Choose a new path or add --force")
            if not output.parent.is_dir():
                raise ValueError(f"Output directory does not exist: {output.parent}")
        data = analyse(load_leases(args.leases), load_events(args.events, args.scope),
                       load_checks(args.checks) if args.checks else [], args.seconds,
                       args.identifiers, demo, args.apply_checks)
        html = render(data)
        for path, content in [(args.out, html), (args.json, json.dumps(data, indent=2))]:
            if path:
                with path.open("w" if args.force else "x", encoding="utf-8") as stream:
                    stream.write(content)
        print("Synthetic example" if demo else ("Identifiers included" if args.identifiers else "Identifiers aliased"))
        print("Initial assessment:", dict(Counter(c["initial"] for c in data["cases"])))
        print("Open", args.out.resolve())
    except (ValueError, OSError, csv.Error) as exc:
        print(f"LeaseShift: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
