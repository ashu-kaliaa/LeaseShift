# LeaseShift

**How many seconds of clock error would change which device matches a network event?**

LeaseShift compares Zeek connection logs with DHCP leases. It shows when an IP address points to one device, when multiple devices fit, and when the available records leave a gap.

[**Try the interactive demo**](https://ashu-kaliaa.github.io/LeaseShift/) · [Case study (PDF)](docs/LeaseShift_Case_Study.pdf) · [Walkthrough](docs/DEMO.md) · [How it works](docs/METHOD.md)

![At the logged time a laptop holds the address. A tablet takes it 18 seconds later. Two clock checks narrow the correction to 4–8 seconds.](docs/handover.svg)

## The 18-second problem

A campus sensor records a connection at **10:14:42**. A laptop holds the address at that moment. At **10:15:00**, the same IP passes to a tablet.

- With **17 seconds** of possible error, only the laptop fits.
- At **18 seconds**, the tablet becomes possible too.
- Two clock checks narrow the correction to **+4 through +8 seconds**. That puts the event back inside the laptop’s lease.

Move the time slider to see where the answer changes. Each result points back to the input rows, so you can check the reasoning or export a single event as JSON.

## Quick start

**Try it in a browser.** [Open the live demo](https://ashu-kaliaa.github.io/LeaseShift/) or choose **Code → Download ZIP**, extract the folder and open `LeaseShift.html` locally. Select **E-001**, try ±17 and ±18 seconds, then turn on **Apply clock checks**. Compare **E-002**, where the leases still overlap. The examples use synthetic data. The downloaded version works offline.

**Analyse your own records.** Use Python 3.11 or later. The application uses only the Python standard library.

```sh
git clone https://github.com/ashu-kaliaa/LeaseShift.git
cd LeaseShift
python3 -m leaseshift --out demo.html
```

## What changed in 1,000 simulated handovers?

The script `evaluate_cases.py` runs 1,000 independent synthetic incidents using seed 327.

| Decision rule | Correct assignments | Wrong assignments | Needs review |
| --- | ---: | ---: | ---: |
| Use the logged timestamp exactly | 883 | 117 | 0 |
| Allow ±30 seconds | 520 | 0 | 480 |
| Apply a reference check within that allowance | 969 | 0 | 31 |

Reference checks reduced the review queue from **480 to 31** in this simulation. All leases were correct and the true offsets were inside the assumed bounds by design. Production logs can violate both assumptions. [Experiment design and failure modes](docs/METHOD.md).

## Run an analysis

From the project directory, select the input format you need. Windows users can substitute `py -3` for `python3`.

```sh
python3 -m leaseshift --leases examples/leases.csv --events examples/events.csv --checks examples/checks.csv --apply-checks --out calibrated.html --json calibrated.json
python3 -m leaseshift --leases examples/leases.csv --events examples/conn.log.jsonl --scope Campus --seconds 30 --out zeek.html
```

Open the resulting HTML locally. Providing your own paths enables aliases for device names, addresses and network scopes by default. Existing reports are protected unless you add `--force`. Use `python3 -m leaseshift --help` to see the options.

### Inputs

| File | Required fields | Meaning |
| --- | --- | --- |
| Leases CSV | `scope,ip,device,start,end` | One actual assignment per row. Include releases and early reassignments when preparing the intervals. |
| Events CSV | `scope,ip,time` | One event per row from the same sensor clock. |
| Zeek JSON lines | `ts` and `id.orig_h` | One JSON object per line. Supply a single network with `--scope`. The connection start and originator address are used. |
| Optional checks CSV | `sensor_time,reference_time,error_ms` | Timestamps for the same moment on both clocks and a bound on the measurement error in milliseconds. |

Use UTF-8, exact headers, explicit UTC offsets and up to six fractional digits. For example, `2026-09-03T10:14:42Z` and `2026-09-03T20:14:42+10:00` identify the same moment. Zeek also accepts numeric epoch seconds. Scope represents a network such as a VLAN or site where an address is meaningful. Separate files are needed for sensors with different clocks. See `examples/` for every supported format.

The lease file uses normalised intervals. Convert vendor-specific DHCP messages before import. A recorded offer or an expiry time that ignores an earlier release can give a misleading result. The tool does not parse packet captures, raw DHCP messages or tab-separated Zeek logs.

## Reproduce the results

```sh
python3 -m unittest discover -v
python3 evaluate_cases.py
```

The 29 tests include a deterministic comparison against exhaustive microsecond checks in 5,000 small random windows. A separate optional parity test needs Node.js 18 or later and no npm packages.

```sh
python3 tests/check_report.py
```

That test compares Python and JavaScript across 2,380 valid event/settings combinations. It uses a small test double for the controls, so it checks application logic without testing browser layout.

## Handling evidence

Use authorised records only. Reports contain exact times, source line references, relationships between records and nearby lease history. Aliases still allow events to be linked. Keep outputs private even with aliasing. `--identifiers` embeds original addresses, scopes and device names in HTML and JSON. A single-event export contains nearby rows and both the initial and selected assessment. Preserve original inputs separately.

The demo uses fabricated records and documentation addresses. No packet capture, scanning, external queries or backend service are required. The tool reports lease evidence. A stable result cannot prove which person or process generated the traffic.

## Project notes

This initial prototype was developed with AI assistance, including the implementation, examples, tests and documentation. All sample records are synthetic. The evaluation script and tests are included so you can reproduce the results and inspect the assumptions.

### References

- [Zeek connection log documentation](https://docs.zeek.org/en/current/reference/logs/conn.html) explains the connection fields.
- [NIST SP 800-92, Guide to Computer Security Log Management](https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-92.pdf) discusses timestamp normalisation and clock synchronisation.
- [ManageEngine lease history](https://www.manageengine.com/dns-dhcp-ipam/help/analyzing-dhcp-lease-and-lease-history.html) illustrates existing historical lookups. This project explores how a match changes across a range of clock corrections.
