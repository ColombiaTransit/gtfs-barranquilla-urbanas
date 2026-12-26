# SIU AMB – direct realtime feasibility audit (26 December 2026)

Scope: steps 1–4 (direct access, daytime samples, field semantics, repeated observations). TPC only, not Transmetro. No GTFS-RT feed, no automatic polling, no static GTFS changes. The test is a bounded anonymous read of the observed public operation, not a license to run a production collector.

## Source and prior evidence

- Public page: https://siu.ambq.gov.co/siu/schedule-mng/schedules
- Endpoint: https://siu.ambq.gov.co/api/pis-gateway/graphql/http
- Historical browser probe: [run 41879685342](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/actions/runs/41879685342); [original code](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/blob/cff04eed4acda3ad2d416fdcb72e4f021b1b8dec/scripts/audit_siu_static_and_realtime.py).
- Historical production bundle notes: [research document](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/blob/34b2b47/docs/siu-static-gtfs-and-realtime-research.md).
- Public organization identifier was verified in the prior organization probe; no guessed private operations, cookie reuse, introspection or authorization bypass.
- Query:

```graphql
query ServiceMngCompressedItineraryListing($organizationId:String) {
  ServiceMngCompressedItineraryListing(organizationId:$organizationId)
}
```

Organization variable: `11faeccb-148a-49ce-920b-33ac5807c2af`. Standard direct HTTPS POST; response property `data.ServiceMngCompressedItineraryListing.compressedModsBase64` is Base64-decoded, zlib-inflated and parsed as JSON. First item is the list of itineraries.

## Reproduce

```bash
python -m unittest discover -s tests -p test_probe_siu_realtime.py -v
python scripts/probe_siu_realtime.py --samples 3 --interval 60
```

Standard-library Python only; no browser. Maximum four requests per run, at least 60 seconds between completed request and the next request, stop on any HTTP/GraphQL/network/schema error. Manual GitHub workflow only. Do not retry a refusal or rate-limit. The script holds record identifiers and exact values only in memory to compare consecutive snapshots, discards them, and exports aggregate metrics and structural classifications only. Test itineraries are excluded via the existing `1234`/PRUEBAS rule. No raw live responses, credentials, coordinates, VINs, plates, individual predicted timestamps, or vehicle traces are exported. The public organization ID is a non-vehicle identifier.

Neither the presence of ETA fields nor the observation of a changed value proves prediction accuracy. `STARTED` is the source status, not proof of actual movement. All times recorded at UTC; Barranquilla is UTC−05:00.

## Findings

### Three consecutive requests (Colombia local time, Saturday during service)

| Metric | 11:28:18 | 11:29:28 | 11:30:35 |
|---|---:|---:|---:|
| HTTP status | 200 | 200 | 200 |
| Response time (s) | 9.59 | 6.01 | 5.15 |
| HTTP response body bytes | 1,106,281 | 1,109,677 | 1,130,801 |
| Itineraries (regular / test) | 34 / 3 | 34 / 3 | 34 / 3 |
| Service records | 162 | 164 | 167 |
| Distinct nonempty vin values | 135 | 137 | 140 |
| Source status STARTED | 47 | 48 | 50 |
| Source status READY_TO_START | 19 | 21 | 20 |
| Source status WAITING_TO_ARRIVE_TO_STARTING_POINT | 96 | 95 | 97 |
| Service-stop records | 29,747 | 30,013 | 30,643 |
| Service-stop IDs matching parent itinerary | 29,747 | 30,013 | 30,643 |
| Future ETA values | 11,006 | 11,228 | 11,536 |
| Populated dts | 2,201 | 2,256 | 2,295 |

Full aggregate evidence: [realtime-probe-2026-12-26.json](realtime-probe-2026-12-26.json). Times above are request start; bucket classification uses current UTC after each response. This exercise ran in the ChatGPT execution environment, not the user's Dutch server; direct reachability from the latter has not yet been established.

### Changes across samples

| Metric | 1 → 2 | 2 → 3 |
|---|---:|---:|
| Matched unambiguous (itinerary ID, service ID) keys | 162 | 164 |
| New service keys | 2 | 3 |
| Missing service keys | 0 | 0 |
| Matched unambiguous service-stop keys | 29,747 | 30,013 |
| Changed non-null ETA values | 2,753 | 1,835 |
| Changed non-null td | 29 | 23 |
| Changed non-null ts | 5 | 1 |
| Changed presence ts | 2 | 0 |
| Changed non-null s | 2 | 1 |
| Changed non-null vin / vp | 0 / 0 | 0 / 0 |
| Changed presence dts | 55 | 38 |

These are comparisons of consecutive observed values, not counts of unique changes across the entire experiment. Some ETA values are historical; never publish them all as future predictions. Distinct VIN count is not the active vehicle count. There are no duplicated service keys within the samples. Service ID stability is demonstrated over minutes only, not across a full duty or midnight.

### Fields

| Field | Observation | Interpretation / limitation |
|---|---|---|
| id | String, unique within parent itinerary in all samples | Strong short-term service-instance identifier candidate |
| vin | String, repeated across services, invariant on matched services | Candidate for stable vehicle key; not necessarily a currently active bus |
| vp | String, no coordinate object/array; unchanged on matched services | Does not establish GPS positions; format checked separately |
| ts | String or null; changes for already populated rows | Not proven to be a fixed departure time; do not use directly as GTFS start_time |
| td | Integer, varies on matched services, often zero across the observed records | Likely distance/route progress: source JS subtracts it from a distance field; units not established |
| eta | Every service-stop record, plausible Unix epoch milliseconds; values change | Candidate absolute predicted/scheduled stop times; use only future and applicable active records after semantics validation |
| realETA | Null throughout three samples | Unavailable in this sample, not usable yet |
| newETA | Null throughout three samples | Unavailable in this sample |
| arrivedTimeStamp | Null throughout three samples | Unavailable in this sample |
| dts | Unix epoch milliseconds, past, with additional values appearing | Candidate observed passage timestamp; must validate against actual stop passage before use |
| s | Three explicit statuses | Status is not proof of movement |

A dedicated actual GPS endpoint is still unproven. Do not generate VehiclePositions using static stop coordinates or assume interpolated positions are actual GPS. TripUpdates has a much stronger basis, but still requires GTFS route/stop crosswalk, frequency trip-instance start_time/start_date, fresh predictions and publication approval. No data has been published as GTFS-RT.

### Additional field-format observation

A fourth, separate direct request with enhanced string classification at 11:31:41 Colombia time (after a further 60-second pause) returned HTTP 200 in 6.55 seconds: 168 services, 140 distinct VIN values, 49 STARTED, 21 READY_TO_START, 98 WAITING_TO_ARRIVE_TO_STARTING_POINT, and 30,871 service-stop IDs, all matched to their parent itinerary.

- `vp`: **168/168 three letters followed by three digits**, strong evidence of vehicle plate format, not a GPS position. It was invariant on matched services across the first three samples. No individual plate retained.
- `vin`: 168/168 digit-only strings, candidate numeric vehicle identifier, no raw value retained.
- `ts`: 49 non-null strings, none recognized as numeric epoch, ISO datetime, or simple clock time; 119 null. Meaning remains unverified.
- `td`: 120 zero values, 48 positive; 42 values in the 3,600–86,400 numeric range, six in 60–3,600. This supports a route-progress hypothesis but does not establish a unit.
- `eta`: 30,871 plausible Unix epoch millisecond values, 11,661 future.
- `dts`: 2,252 populated past Unix epoch millisecond timestamps.
- `realETA`, `newETA`: all null.

Evidence: [realtime-format-probe-2026-12-26.json](realtime-format-probe-2026-12-26.json). This fourth request is in a separate file because the format classifier was added after the initial three-sample probe had begun. No comparison across sample 3 and the fourth request is claimed. Seven synthetic unit tests passed (decode, format detection, timestamp units, count comparisons, ambiguous-key exclusion, empty data, no identifiers in aggregate, and test-itinerary exclusion).

**Result:** Step 1 and 2 completed. Step 3 has strong evidence for several fields and explicit unresolved semantics for others; step 4 demonstrates changing ETAs, service status, td, and newly appearing dts. Direct access is confirmed from the execution environment; Dutch-server reachability and production rights remain open. No GPS positions have been verified.

## Next steps

1. Confirm the meaning of td and dts, and verify whether another public operation carries actual coordinates or only a service progress indicator.
2. Repeat a bounded test on a weekday and at the start/end of service; check service key lifecycle.
3. Build the route/stop UUID crosswalk against the current TPC GTFS and explicitly resolve shared/merged stops and variants.
4. Only then prototype TripUpdates with stable frequency trip instances; use time rather than inferred delay if available and validated.
5. Seek permission for continual polling and redistribution. The tests do not establish licensing or production rate limits.

