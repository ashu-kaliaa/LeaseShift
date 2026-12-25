# Investigating a campus Wi-Fi handover

The sample uses two networks, Campus and Guest. Both use 192.0.2.42. The network scope is part of the lookup key, so a lease on Guest cannot explain a connection on Campus.

## Follow the evidence

Open the bundled HTML file. The events are fictional.

**0–15 seconds.** Select E-001. A laptop holds 192.0.2.42 when the sensor logs the connection. The tablet gets the same address 18 seconds later. What if the clocks disagree?

**15–30 seconds.** Drag the slider to 17 seconds and then 18. The end of the laptop’s lease is excluded, so the tablet becomes possible exactly at the boundary. Show the source rows.

**30–45 seconds.** Set 30 seconds and apply the clock checks. The first permits +2 through +8 seconds. The second permits +4 through +10. Both can be true from +4 to +8. The event now falls entirely within the laptop’s lease.

**45–60 seconds.** Select E-002. The records still conflict. Check independent records before associating either device with the traffic. Export that event as JSON and inspect the row references.

## Repeat the analysis five seconds before the handover

Copy `examples/events.csv` to `practice.csv` in the project root. Change the first event to `2026-09-03T10:14:55Z`. Keep the clock checks and run the command below from the project directory.

```sh
python3 -m leaseshift --events practice.csv --leases examples/leases.csv --checks examples/checks.csv --apply-checks --out practice.html
```

The corrected time ranges from 10:14:59 to 10:15:03. Both devices are possible. In the source evidence, look for the handover at 10:15:00.

## A useful negative control

Compare E-004, where Camera 04 renews the same address. The source row changes, but the candidate device stays the same. A method that counted lease rows instead of distinct devices would incorrectly flag a handover.
