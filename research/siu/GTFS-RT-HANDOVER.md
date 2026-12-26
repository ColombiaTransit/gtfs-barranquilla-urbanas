# SIU AMB — GTFS Realtime research handover

**Status: research phase parked on 26 December 2026.** The static TPC GTFS remains unchanged. This is a consolidated, current index; the dated reports preserve the original findings, including earlier hypotheses that were subsequently resolved.

## Source and access

- Public SIU page: https://siu.ambq.gov.co/siu/schedule-mng/schedules
- Public GraphQL POST: https://siu.ambq.gov.co/api/pis-gateway/graphql/http
- Operation: `ServiceMngCompressedItineraryListing($organizationId:String)`, organization ID `11faeccb-148a-49ce-920b-33ac5807c2af`.
- Decode `data.ServiceMngCompressedItineraryListing.compressedModsBase64` using Base64, zlib, then JSON; first array contains itineraries.
- Six successful browserless, unauthenticated API requests on 26 December; no credentials, individual vehicle identifiers, positions, exact live timestamps or raw payloads persisted. Reachability from the user's Dutch server is unverified.
- Full payload ~1.1 MB per request, ~48–49 GB/month at 60 seconds nonstop before transport compression, so do not design a high-frequency collector without reviewing load and rights. No smaller public vehicle/ETA operation established. The observed subscription exposes schedule metadata, not a GPS feed; it was not invoked.

## Findings (latest interpretation)

| Field | Meaning / evidence | Limits |
|---|---|---|
| `itinerary.id`, `stops[].id` | Route-variant and stop-occurrence UUIDs | Need ordered crosswalk to current GTFS; not always physical stop IDs |
| `servs[].id` | Service-instance candidate; stable across successive snapshots | No full-day/midnight lifecycle tested |
| `vin`, `vp` | Digit-only vehicle identifier and plate-shaped string | Not GPS; no raw identifiers retained |
| `s` | STARTED / READY_TO_START / WAITING_TO_ARRIVE_TO_STARTING_POINT | Status not proof of movement |
| `ts` | Punctuality code: DELAYED, SLIGHTLY_DELAYED, ON_TIME, SLIGHTLY_AHEAD_OF_TIME, AHEAD_OF_TIME, NOT_APPLICABLE | Not a timestamp or quantitative delay |
| `dis` | Cumulative distance in metres, supported by geodesic ratio | Complete for 20 of 34 regular itineraries |
| `td` | Route progress in metres, supported by source UI and sampling | Stepwise or corrected; implausible jumps; no actual GPS fix/timestamp |
| `eta` | Absolute epoch milliseconds, changes between samples | Past and future values; forecast accuracy unverified |
| `dts` | Likely recorded passage timestamp in epoch ms | Gaps, lag, extreme speeds and nonmonotonic values; not independently verified |
| `realETA`, `newETA` | Null in sampled data | Not usable yet |

Results: 37 itineraries including 3 test itineraries, 34 regular; 162–173 service records in six samples; 2,753 then 1,835 changing ETA values in consecutive early samples. Later comparison: 25/52 matched started services increased td, 43 new dts records (32 within observation window, 11 earlier), and 2,558 previously populated matched dts remained unchanged. Source `dis` increment/geodesic distance median 1.003 across 3,595 adjacent pairs. No real GPS positions verified.

## Static crosswalk

Of 6,624 regular stop occurrences, 2,900 have direct GTFS stop IDs and 3,058 additional candidate aliases are present (5,958 / 6,624 = 89.95%). 666 remain unmatched. 33/34 top pattern candidates reach 70% stop membership, 15/34 reach 90%. These are diagnostic results, not an accepted ordered mapping. PT2B has 42/217 membership matches and is the main alias gap. PT4/PT5 variants and circular/merged stops require special review.

## Deliverables and reproducing

- [Direct API and field-format report](realtime-probe-2026-12-26.md) and [three-sample metrics](realtime-probe-2026-12-26.json), [format sample](realtime-format-probe-2026-12-26.json).
- [Progress, passage and crosswalk report](progress-and-crosswalk-2026-12-26.md), [two-sample metrics](progress-probe-2026-12-26.json), [bundle evidence](public-schedule-bundle-audit-2026-12-26.json), [static diagnostic](gtfs-crosswalk-diagnostic-2026-12-26.json).
- [PR #10](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/pull/10) and [PR #11](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/pull/11) are merged; GTFS build/validator green; ten local research tests passed.
- Manual workflow [Probe SIU realtime](../../.github/workflows/probe-siu-realtime.yml), no scheduled polling.

```bash
python -m unittest discover -s tests -p 'test_*siu*.py' -v
python scripts/audit_siu_gtfs_crosswalk.py  # offline
# Only bounded research when authorized, not a cron job:
python scripts/probe_siu_realtime.py --samples 3 --interval 60
python scripts/probe_siu_progress.py --samples 2 --interval 60
```

## Handover checklist when research resumes

- [ ] Resolve 666 candidate/unmatched occurrences, especially PT2B; validate ordered and directional mapping including PT4/PT5.
- [ ] Establish stable frequency trip instance identity (`trip_id`, `start_date`, `start_time`), lifecycle and calendar; never derive fixed start time from a mutable ETA alone.
- [ ] Build/test an internal TripUpdates prototype with future, applicable stop predictions and ambiguity/staleness filters.
- [ ] Evaluate dts passage quality over an authorized longer sample; filter gaps, duplicates, outliers, and compare with independent observations before modifying static travel times.
- [ ] If useful, estimate position using aligned SIU and GTFS distance coordinates; keep any approximation separate from GPS and do not publish as measured VehiclePositions.
- [ ] Test reachability from the intended host and agree API loading, licensing and redistribution rights before production polling/publication.
- [ ] ServiceAlerts not researched.

**Research conclusion:** TripUpdates are technically promising, historical passage times may improve static GTFS, but no production GTFS-RT feed or collector exists. Resume from this handover, not the initial APK/JS investigation.
