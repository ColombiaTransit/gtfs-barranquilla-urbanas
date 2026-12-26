# SIU AMB – progress, passage timestamps, public operations and static crosswalk

Follow-up to [direct API audit](realtime-probe-2026-12-26.md) and merged PR #10. No permanent collection, live individual records, GPS output, or feed changes. All live requests use the same anonymous, browserless POST. Two daytime requests, at least 60 seconds between completed request and the next. Only aggregate metrics and static route/stop metadata are persisted.

## 1. Public frontend evidence

The current HTML serves two entry scripts. The main entry route explicitly lazy-loads chunks 2, 7, 32, and 37 for the public schedule screen. All six publicly referenced files were retrieved and scanned (hashes and source URLs in [bundle audit](public-schedule-bundle-audit-2026-12-26.json)). No raw JavaScript is committed.

The schedule module `37.4ac577f1.chunk.js` contains:
- A remaining-distance calculation that subtracts service `td` from stop `dis`. The app sorts by this residual and filters out negative remaining distances.
- `ts` used as a style selector for the enum DELAYED, SLIGHTLY_DELAYED, ON_TIME, SLIGHTLY_AHEAD_OF_TIME, AHEAD_OF_TIME, NOT_APPLICABLE. It is not a timestamp.
- `vp` displayed next to `vin` as vehicle identifying text; the previous format test showed plate-shaped strings.
- Truthy `dts` marks stops whose ETA is used to suppress already-passed predictions. This supports passage semantics, without independent ground truth.
- The only public transport query found in these route-specific chunks is the known `ServiceMngCompressedItineraryListing`. The subscription `onServiceMngPisScheduleModified` returns schedule metadata (id, organizationId, name, description, active, metadata), not a direct GPS/ETA payload. The UI refreshes its listing on initial load, explicit refresh, and an effect that depends on the subscription result. No fixed interval timer found in that route chunk. Subscription not invoked in this audit; no smaller public realtime query confirmed elsewhere.

## 2. Live validation

[Aggregate results](progress-probe-2026-12-26.json); local Colombia time, 26 December 2026.

| Metric | 11:42:35 | 11:43:42 |
|---|---:|---:|
| HTTP | 200 | 200 |
| Response time | 6.77 s | 3.05 s |
| Regular itineraries / static stop occurrences | 34 / 6,624 | 34 / 6,624 |
| Fully numeric and nondecreasing dis itineraries | 20 | 20 |
| Numeric dis occurrences | 3,623 | 3,623 |
| Services / STARTED | 170 / 53 | 173 / 53 |
| Started td within numeric route distance range | 52/53 | 52/53 |
| Started comparable last dts stop / next stop, td between them | 50/51 | 49/50 |
| Populated, past dts | 2,677 | 2,601 |
| dts values within previous 5 min | 215 | 203 |
| Services with nondecreasing dts order / services with dts | 49/52 | 48/51 |
| Services whose dts starts at first stop and has no gaps | 10/52 | 9/51 |
| Non-null ts recognized punctuality codes | 53/53 | 53/53 |

### Distance units and movement

3,595 adjacent stop pairs with positive `dis` increment and straight-line separation at least 20 m gave median increment/geodesic distance **1.003**, p90 **1.296**. This strongly establishes metres for `dis`, and the frontend subtraction plus progress checks strongly supports metres for `td`. This is not a map match or distance survey; large ratios (max 22.907) can arise from circuitous routes or inconsistencies. Source `dis` is missing on 14 regular itineraries and is not interchangeable with our GTFS shape-distance coordinate without an alignment check.

Of 52 matched STARTED services with numeric td in both samples, 25 increased and 27 did not change; none decreased in this short observation. The maximum difference was 8,006 source units over ~63 seconds, suggesting a physically implausible ~456 km/h if treated as continuous movement. The median `td - dis(last dts stop)` was zero. This looks like a potentially stepwise or corrected route-progress signal rather than verified continuous GPS. Do not construct a VehiclePosition with a fabricated GPS fix, timestamp, or speed. An internal estimate from aligned GTFS shapes would have to be explicitly identified as estimated, with outlier, staleness and ambiguity filtering.

### Passage and punctuality

In the second sample, 2,558 previously populated matched stop timestamps were unchanged, and 43 previously missing timestamps appeared; 32 lay within the observation interval and 11 before its start. The median newly visible timestamp age was 48.9 s (p90 69.9 s; max 167 s). All observed dts values were epoch milliseconds in the past. This is strong evidence for an observed stop-passage timestamp, but not proof that each represents an accurately measured physical passage; records can be delayed, skipped, corrected or inferred upstream.

2,449 consecutive-stop, nonnegative dts intervals in the second sample had median 34.0 s. Conditional speed (using positive time intervals and nonnegative dis difference) across 2,435 adjacent pairs had median 24.9 km/h, p90 48.2 km/h and max 208.1 km/h. Zero intervals, extreme times/speeds, gaps, non-monotonic timestamps, loops, and duplicates must be filtered. The samples are not independent across measurements. Do not infer delay from dts minus current eta: eta can change after the event.

All populated ts values were recognizable punctuality categories. Second sample: DELAYED 25, SLIGHTLY_DELAYED 7, ON_TIME 5, SLIGHTLY_AHEAD_OF_TIME 4, AHEAD_OF_TIME 12, and 120 null. No conversion to exact delay minutes is established.

## 3. Offline crosswalk screening

Source is the committed static TPC snapshot at merge commit `9443a6d91944f8922a49c9b1c6d35a36496ab49b`. [Diagnostic JSON](gtfs-crosswalk-diagnostic-2026-12-26.json) uses the SIU route-stop sequence snapshot and the historical candidate-alias table, plus current `data/stops.csv`, `data/patterns.csv` and `route_matches.csv`. No new live IDs needed. A source occurrence gets a direct SIU-prefixed ID match first; otherwise a historical candidate alias may match. Duplicate counting is avoided per occurrence; membership alone does not establish a correct direction, ordering, variant or duplicated-stop handling.

| Coverage | Occurrences |
|---|---:|
| Regular SIU source occurrences | 6,624 |
| Direct SIU ID present in TPC | 2,900 |
| Additional historical alias present in TPC | 3,058 |
| Total membership in some pattern | 5,958 (89.95%) |
| Unmatched by this ID-only diagnostic | 666 |
| Itineraries whose top pattern has ≥70% membership | 33/34 |
| Itineraries whose top pattern has ≥90% membership | 15/34 |

Examples (not automatically approved route mappings):

| SIU name | Top TPC pattern | Matching stop occurrences |
|---|---|---:|
| El Bosque Campo Alegre | B8 | 205/210 |
| Las Flores Cordialidad | B12 | 234/239 |
| Makro | B17 | 167/174 |
| Circunvalar Via 40 | PT4 | 127/132 |
| Via 40 Circunvalar | PT5 | 118/124 |
| Villa Carolina Zoológico | B11 | 127/139 |
| Villa San Pablo | PT1VSP | 123/141 |
| Calle 30 Prado Los Mantiales | PT2B | 42/217 |

PT2B is the main alias gap: the historical crosswalk file lacks its 217 occurrences, while the current GTFS has a PT2B pattern based on SIU. Inspect canonical stop collapse, coordinates and ordered matching before assigning the other stops. Top overlaps on PT4/PT5 are evidence, not proof: both routes share stretches, and other routes compete. The previous Villa Carolina mapping to B11B is stale; current provenance already identifies B11. No changes were made to the feed.

## 4. Reproduction and follow-up

```bash
python -m unittest discover -s tests -p 'test_*siu*.py' -v
python scripts/probe_siu_progress.py --samples 2 --interval 60
python scripts/audit_siu_gtfs_crosswalk.py
```

Ten targeted unit tests passed (seven in previous probe, three in this batch). Static diagnostics can be reproduced without requesting SIU again. No scheduled jobs added. Both live aggregate observations were performed from the execution environment, not the user's Dutch server.

Next: validate alias and stop-sequence alignment (especially PT2B, PT4/PT5), define frequency trip start_time from source evidence rather than the mutable ETA, model a conservative TripUpdates prototype with future stops only, evaluate historical passage quality over a longer authorized observation, and seek API reuse/production polling permission. No live GTFS-RT feed generated or published.
