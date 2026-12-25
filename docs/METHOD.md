# How LeaseShift reaches a decision

## The model

Let `t` be the sensor time. Let `d` be the correction added to that time to put it on the lease server’s clock. For a lease starting at `s` and ending at `e`, a candidate must meet all three conditions.

1. The event and lease share the same network scope.
2. Both refer to the same normalised IPv4 or IPv6 address.
3. `s <= t + d < e`. A lease stops counting at its end.

All calculations use integer microseconds. An event at exactly the handover belongs to the next lease. A negative change may therefore show as −12.000001 s when the previous lease ends precisely 12 seconds before the event. This is deliberate.

The analyst chooses a symmetric initial bound between zero and 120 seconds. Each optional clock observation contributes an interval centred on `reference_time - sensor_time`, extended by the measurement error on either side. The effective window is the intersection of all applicable intervals. A disjoint intersection blocks the result. If offsets drift or the clock jumps, split the case at the change and use separate checks.

## Implementation

1. `inputs.py` validates headers, IP formats, timestamps, UTF-8 labels and JSON fields. It normalises time to UTC and keeps the input line number.
2. `core.py` groups leases by network and IP. It sorts start and end boundaries, processes ends before starts and snapshots the active rows after all changes at each timestamp.
3. A binary search locates the state at the start of the ±120-second horizon. A short sweep emits each run of active rows as a closed interval of integer offsets. For example, a lease ending at +18 seconds has a last valid offset of +17,999,999 microseconds.
4. `classify` examines every run touching the selected window. Renewals of the same device count once. `first_change` finds the nearest signed offset where the set differs from that at the sensor timestamp. Equal distances prefer the negative offset. It describes the uncalibrated timeline even if the clock checks are on.
5. `report.py` replaces identifiers with per-report aliases by default and embeds only selected fields. `report.js` recomputes the result as the analyst changes the settings. JSON is escaped before insertion in the HTML template. The report uses no external resources.

For L lease rows, sorting costs O(L log L). If A is the total number of active row references in the snapshots, index construction takes O(L log L + A) time and O(L + A) storage. A lookup takes O(log B + K + R) before sorting candidate labels, with B boundaries for the address, K spans in view and R active row references visited. Broad overlaps increase A. Each address is limited to 64 simultaneous lease records. The prototype limits input to 16 MiB per file, 100,000 lease rows, 5,000 events, 1,000 checks and 120,000 combined spans and references per report. Review smaller extracts of dense logs.

## Verdict priority

| Result | Condition | What would help |
| --- | --- | --- |
| Unmatched | No candidate at any feasible time | Verify the network scope, static assignments and missing records. |
| Conflict | At least two device identifiers coexist at some feasible instant | Check overlapping claims, stale lease records and duplicated sources. |
| Handover | Different devices cover different possible times without a simultaneous conflict | Collect a reliable clock check or an independent association record. |
| Partial | Exactly one device appears and at least one possible instant is uncovered | Look for renewals, release records or missing log segments. |
| Stable | The same single device covers every possible instant | Corroborate with independent endpoint evidence before identifying a sender. |

A handover or conflict can also contain a gap. The exported assessment preserves the gap flag. A stable classification is conditional on the input records and time assumptions. It is not an identity claim or probability.

## Reproducible evaluation

`evaluate_cases.py` generates 1,000 independent incidents with a handover at zero. A device A lease ends and a B lease starts at exactly zero. The true time is uniform over integer milliseconds from −60,000 to +60,000. The true correction is uniform from −30,000 to +30,000 milliseconds. Subtracting it from the true time yields the logged timestamp.

Each simulated observation measures that correction with uniformly sampled error between −2,000 and +2,000 milliseconds. The bounded method intersects the resulting ±2 second interval with the ±30 second allowance. Each trial has its own sensor and calibration. It does not reuse the two clock checks from the interactive example.

A single-device result is scored against the simulated true lease. All other results go to review. The three rules use the same events. An exact lookup assigns every case and makes 117 wrong choices. The wide bound leaves 480 events unresolved. Adding the simulated check drops that to 31. This is a sensitivity experiment under known conditions. It is not a field trial.

## Where it fails

A shared public IP behind NAT, an unauthorised static assignment, a reused device label, a missing release or a clock correction outside the chosen bound can invalidate the conclusion. An event with long duration is assessed only at its start. Observations from different sensors cannot share a correction by default. A result may be stable even if the underlying lease source is wrong.

A useful extension would be to compare the conclusions with independently collected access-point association records in a controlled lab and measure how often a missing lease changes a stable match.
